import pytest

from test.conftest import clean


# Чистим перед каждым тестом: тест стартует с пустой базой, даже если предыдущий
# прогон (или тесты из другой папки) оставили документы.
# Через sync-клиент, чтобы фикстура одинаково работала и для sync-, и для async-тестов.
@pytest.fixture(autouse = True)
def clean_database(test_sync_database_factory):
    clean(test_sync_database_factory)
