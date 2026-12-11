import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

load_dotenv()


@pytest.fixture(scope="session")
def engine():
    url = os.getenv("TEST_DATABASE_URL")
    # Safety guard: never run tests against the development database.
    if not url or make_url(url).database != "volunteer_board_test":
        pytest.exit("TEST_DATABASE_URL must point to volunteer_board_test", returncode=1)

    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.attributes["url"] = url
    command.upgrade(config, "head")  # tests use the real migration

    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    """Each test runs in a transaction that is rolled back afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
