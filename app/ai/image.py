import base64
import hashlib
import io
import re
import textwrap
from typing import Protocol

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole
from PIL import Image, ImageDraw, ImageFont

from settings.settings import Settings


class ImageRejectedError(Exception):
    """Генератор отказался рисовать (модерация) — это статус REJECTED, а не FAILED."""


class ImageGenerator(Protocol):
    # Синхронный вызов, а не submit/poll: GigaChat отдаёт file_id в том же ответе,
    # поллить нечего. Возвращает байты JPG — сохранение файла не забота генератора.
    def generate(self, prompt: str, negative: str, seed: int) -> bytes: ...


# GigaChat рисует встроенной функцией text2image внутри обычного чата и кладёт
# в content тег <img src="uuid" fuse="true"/>, иногда в окружении текста.
# Регулярка вместо BeautifulSoup из примеров Сбера: ради одного атрибута
# HTML-парсер в зависимости не нужен.
IMG_SRC_RE = re.compile(r'<img\s+[^>]*src="([^"]+)"')

# Системный промпт отбивает охоту поговорить: без него модель на часть запросов
# отвечает текстом вместо картинки, и это неотличимо от отказа модерации.
IMAGE_SYSTEM_PROMPT = (
    "Ты — художник. На каждый запрос пользователя рисуешь ровно одно изображение "
    "по его описанию, ничего не уточняя и не добавляя от себя."
)


class GigaChatImageGenerator:
    def __init__(self, settings: Settings):
        self.client = GigaChat(
            credentials = settings.GIGACHAT_CREDENTIALS.get_secret_value(),
            scope = settings.GIGACHAT_SCOPE,
            model = settings.GIGACHAT_IMAGE_MODEL,
            ca_bundle_file = settings.GIGACHAT_CA_BUNDLE_FILE or None,
            verify_ssl_certs = settings.GIGACHAT_VERIFY_SSL_CERTS,
        )

    def generate(self, prompt: str, negative: str, seed: int) -> bytes:
        # Параметров seed и negative у text2image нет. Negative можно хотя бы
        # передать словами, seed не передаётся никак: преемственность между шагами
        # держится только на полном перерендере промпта из SceneState.
        user_text = f"Нарисуй: {prompt}"
        if negative:
            user_text += f"\nНа изображении не должно быть: {negative}"

        response = self.client.chat(Chat(
            messages = [
                Messages(role = MessagesRole.SYSTEM, content = IMAGE_SYSTEM_PROMPT),
                Messages(role = MessagesRole.USER, content = user_text),
            ],
            function_call = "auto",
        ))
        content = response.choices[0].message.content

        # Нет <img> — значит модель не стала рисовать. Обычно это отказ модерации,
        # и её текст — единственное объяснение, которое можно показать пользователю.
        match = IMG_SRC_RE.search(content)
        if match is None:
            raise ImageRejectedError(content)

        return base64.b64decode(self.client.get_image(match.group(1)).content)


class FluxImageGenerator:
    """Локальный FLUX через diffusers: открытые веса, без сети и счетов.

    ТЗ img2img не предполагает — только text2image; преемственность между шагами
    сцены держится на полном перерендере промпта из SceneState, как у GigaChat.
    Пайплайн грузится в конструкторе и занимает ~12 ГБ VRAM: воркер держит
    image_generator один на процесс (cached_property в BaseTask), пересоздавать
    модель на каждую задачу было бы невозможно, поэтому IMAGE_PROVIDER=flux
    имеет смысл только на машине воркера с GPU.
    """

    def __init__(self, settings: Settings):
        # Импорт здесь, а не наверху файла: импорт torch занимает секунды и грузит
        # CUDA-библиотеки, а провайдерам gigachat/stub он на каждый запуск не нужен.
        try:
            import torch
            from diffusers import FluxPipeline
        except ImportError as exc:
            raise RuntimeError(
                "IMAGE_PROVIDER=flux требует пакеты torch и diffusers: "
                "pip install torch diffusers"
            ) from exc

        self._torch = torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self._pipe = FluxPipeline.from_pretrained(
            settings.FLUX_MODEL,
            torch_dtype = torch.bfloat16 if device == "cuda" else torch.float32,
            token = settings.FLUX_HF_TOKEN.get_secret_value() or None,
        )
        self._pipe.to(device)
        self._steps = settings.FLUX_NUM_INFERENCE_STEPS
        self._guidance = settings.FLUX_GUIDANCE_SCALE

    def generate(self, prompt: str, negative: str, seed: int) -> bytes:
        # FLUX guidance-distilled — negative почти не влияет на результат, но
        # вреда тоже нет; выбрасывать информацию из render_prompt незачем.
        generator = self._torch.Generator(device = self._pipe.device).manual_seed(seed)
        image = self._pipe(
            prompt = prompt,
            negative_prompt = negative or None,
            num_inference_steps = self._steps,
            guidance_scale = self._guidance,
            generator = generator,
        ).images[0]

        buffer = io.BytesIO()
        image.save(buffer, format = "JPEG")
        return buffer.getvalue()


class StubImageGenerator:
    """Заглушка для dev и тестов: без сети и ключей, детерминированная по входу.

    На картинке напечатан промпт — так в dev видно, что именно ушло бы в генератор.
    """

    SIZE = (1024, 1024)

    def generate(self, prompt: str, negative: str, seed: int) -> bytes:
        # Цвет фона из seed: разные сцены различимы на глаз, одна сцена — одного цвета.
        background = tuple(hashlib.sha256(str(seed).encode()).digest()[:3])

        image = Image.new("RGB", self.SIZE, background)
        text = "\n".join(textwrap.wrap(prompt, width = 45)) + f"\n\nseed: {seed}"
        ImageDraw.Draw(image).multiline_text(
            (40, 40), text, font = self._load_font(), fill = (255, 255, 255))

        buffer = io.BytesIO()
        image.save(buffer, format = "JPEG")
        return buffer.getvalue()

    @staticmethod
    def _load_font() -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        # Встроенный шрифт Pillow без кириллицы — промпт превратился бы в квадраты.
        # DejaVu ставится в образ (docker/app.Dockerfile); без него заглушка
        # всё равно рисуется, просто нечитаемо — падать из-за шрифта ей незачем.
        try:
            return ImageFont.truetype("DejaVuSans.ttf", 32)
        except OSError:
            return ImageFont.load_default(32)


def get_image_generator(settings: Settings) -> ImageGenerator:
    if settings.IMAGE_PROVIDER == "gigachat":
        return GigaChatImageGenerator(settings)

    if settings.IMAGE_PROVIDER == "flux":
        return FluxImageGenerator(settings)

    if settings.IMAGE_PROVIDER == "stub":
        return StubImageGenerator()

    raise ValueError(f"Неизвестный IMAGE_PROVIDER: {settings.IMAGE_PROVIDER!r}")
