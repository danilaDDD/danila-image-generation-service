import hashlib
import io
import uuid
from dataclasses import dataclass

from PIL import Image

from app.ai.image import ImageGenerator
from app.ai.storage import LocalStorage
from app.utils.datetime_utils import utcnow


@dataclass(frozen = True)
class GeneratedImage:
    """То, что воркер дописывает в элемент images[] после генерации.

    Имена полей совпадают с SceneImage, чтобы задача могла сделать
    image.model_copy(update = asdict(generated)) без ручного перекладывания.
    """

    url: str
    storage_path: str
    sha256: str
    width: int
    height: int
    size_bytes: int


class ImageService:
    def __init__(self, generator: ImageGenerator, storage: LocalStorage, url_prefix: str):
        self.generator = generator
        self.storage = storage
        self.url_prefix = url_prefix.rstrip("/")

    def generate(self, prompt: str, negative: str, seed: int) -> GeneratedImage:
        """Генерирует картинку и кладёт её в хранилище.

        Только файл: запись в БД — забота вызывающего, и делается строго после
        этого метода (ТЗ, 9: сначала файл, потом документ). ImageRejectedError
        и ошибки генератора пробрасываются как есть — их статусы решает задача.
        """
        data = self.generator.generate(prompt, negative, seed)

        # Открываем ещё и для проверки: если генератор вернул не картинку
        # (HTML с ошибкой, обрезанный ответ), падаем здесь, а не сохраняем мусор.
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
            width, height = image.size

        # Свой uuid на каждый файл, а не uuid сцены: картинок у сцены много.
        # GigaChat отдаёт JPG — отсюда расширение, а не .png из ТЗ.
        now = utcnow()
        storage_path = f"images/{now:%Y/%m/%d}/{uuid.uuid4()}.jpg"
        self.storage.put(storage_path, data)

        return GeneratedImage(
            url = f"{self.url_prefix}/{storage_path}",
            storage_path = storage_path,
            sha256 = hashlib.sha256(data).hexdigest(),
            width = width,
            height = height,
            size_bytes = len(data),
        )
