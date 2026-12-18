from pathlib import Path

import pytest

from fifa_wc2022.clean import build_tables
from fifa_wc2022.documents import build_countries, build_stadiums
from fifa_wc2022.documentstore import build as build_documents_db
from fifa_wc2022.relational import build as build_relational

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


@pytest.fixture(scope="session")
def tables():
    return build_tables(RAW)


@pytest.fixture(scope="session")
def documents(tables):
    return build_countries(tables), build_stadiums(tables)


@pytest.fixture(scope="session")
def sql_store(tables):
    with build_relational(tables) as store:
        yield store


@pytest.fixture(scope="session")
def doc_store(documents):
    with build_documents_db(*documents) as store:
        yield store
