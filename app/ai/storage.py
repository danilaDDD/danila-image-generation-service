import os
import tempfile
from pathlib import Path


class LocalStorage:
    """Файлы на локальном диске, ключ — путь относительно base_dir.

    Синхронный, хотя ТЗ (8) рисует Storage на aiofiles: картинки пишет воркер,
    а он синхронный. Асинхронный вариант понадобится API, когда дойдёт до удаления
    сцен, — тогда и появится, с тем же форматом ключей.
    """

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)

    def put(self, key: str, data: bytes) -> None:
        target = self.base_dir / key
        target.parent.mkdir(parents = True, exist_ok = True)

        # Временный файл в той же директории и os.replace(): переименование атомарно
        # только в пределах одной файловой системы. Так nginx никогда не отдаст
        # недописанный файл, а упавший воркер не оставит битый под настоящим именем.
        fd, tmp_path = tempfile.mkstemp(dir = target.parent, suffix = ".tmp")
        try:
            with os.fdopen(fd, "wb") as tmp_file:
                tmp_file.write(data)
                # Без fsync после сбоя питания rename мог бы пережить данные:
                # на диске окажется файл с настоящим именем и нулевой длиной.
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            # mkstemp создаёт файл с правами 600. Воркер в контейнере работает
            # от root, поэтому без явного chmod файл не прочитают ни nginx,
            # ни пользователь на хосте, открывающий ./media напрямую.
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, target)
        except OSError:
            Path(tmp_path).unlink(missing_ok = True)
            raise
