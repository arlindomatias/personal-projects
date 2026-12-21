from importlib.resources import files

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row


def connect(settings, vectors=True):
    connection = psycopg.connect(settings.database_url.get_secret_value(), row_factory=dict_row)
    if vectors:
        register_vector(connection)
        connection.commit()
    return connection


def initialize(settings):
    with connect(settings, vectors=False) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(731906)")
        connection.execute(files("memory_retrieval").joinpath("schema.sql").read_text())


def all_notes(connection):
    return connection.execute(
        "SELECT n.*, f.path FROM notes n JOIN files f ON f.id = n.id ORDER BY f.path"
    ).fetchall()


def check_version(connection, embedder):
    row = connection.execute("SELECT * FROM settings").fetchone()
    if not row or row["embedding_version"] != embedder.version:
        raise ValueError("Run ingestion with this embedding version first")
    return row
