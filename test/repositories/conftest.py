import pytest

from test.conftest import clean


# Чистим после каждого теста, а не до: упавший тест не оставит документов следующему.
# Коллекции очищаются, а не дропаются — так сохраняются индексы.
# Через sync-клиент, чтобы фикстура одинаково работала и для sync-, и для async-тестов.
@pytest.fixture(autouse = True)
def clean_database(test_sync_database_factory):
    yield
    clean(test_sync_database_factory)
