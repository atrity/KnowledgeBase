import pytest
from sqlmodel import Session
from app.db import engine, init_db


@pytest.fixture(autouse=True, scope="session")
def _create_schema():
    init_db()


@pytest.fixture
def session():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()
