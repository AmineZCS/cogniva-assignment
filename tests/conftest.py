import os

import pytest
from sqlalchemy import text

from app.db import Base, make_engine, make_session_factory


@pytest.fixture(scope="session")
def engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set (run `make test`)")
    eng = make_engine(url)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture
def session_factory(engine):
    with engine.begin() as c:
        c.execute(text("TRUNCATE invoices"))
    return make_session_factory(engine)
