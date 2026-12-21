import os
import re
import secrets
from uuid import uuid4

import numpy as np
import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from tokenizers import Tokenizer, models, pre_tokenizers

from memory_retrieval.config import Settings


class FakeEmbedder:
    dimension = 384
    version = "test-model-v1"

    def __init__(self):
        self.tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
        self.tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
        self.calls = 0

    def embed(self, texts):
        self.calls += len(texts)
        vectors = []
        for text in texts:
            vector = np.zeros(384, dtype=np.float32)
            for word in re.findall(r"\w+", text.lower()):
                vector[sum(word.encode()) % 384] += 1
            vector[383] += 0.001
            vectors.append(vector / np.linalg.norm(vector))
        return vectors

    def query(self, text):
        return self.embed([text])[0]


@pytest.fixture
def embedder():
    return FakeEmbedder()


@pytest.fixture
def settings(tmp_path):
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL for Postgres integration tests")
    schema = "test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    yield Settings(
        _env_file=None,
        corpus_root=corpus,
        api_token=secrets.token_urlsafe(32),
        database_url=make_conninfo(dsn, options=f"-c search_path={schema},public"),
    )
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
