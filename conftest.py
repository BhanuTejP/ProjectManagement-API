import django
import pytest
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")


@pytest.fixture(scope="session")
def django_db_setup():
    pass


def pytest_configure(config):
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.development"
