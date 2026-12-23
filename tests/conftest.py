import pytest


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    from app import main
    main._hits.clear()
    yield
