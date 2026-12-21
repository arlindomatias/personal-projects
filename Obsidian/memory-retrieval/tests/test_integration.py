import pytest
from fastapi.testclient import TestClient

from memory_retrieval.api import create_app
from memory_retrieval.database import connect
from memory_retrieval.ingest import ingest

pytestmark = pytest.mark.integration


def write(settings, path, text):
    destination = settings.corpus_root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text)
    return destination


def test_incremental_updates_deletes_renames_and_links(settings, embedder):
    source = write(settings, "A.md", "# A\n[[B#Memory]]\n")
    target = write(settings, "B.md", "# B\n## Memory\nDurable fact.\n")
    assert ingest(settings, embedder)["changed"] == 2
    calls = embedder.calls
    assert ingest(settings, embedder)["changed"] == 0
    assert embedder.calls == calls
    with connect(settings) as connection:
        assert connection.execute("SELECT status FROM links").fetchone()["status"] == "resolved"
    target.rename(target.with_name("C.md"))
    result = ingest(settings, embedder)
    assert result["changed"] == 1 and result["deleted"] == 1
    with connect(settings) as connection:
        assert connection.execute("SELECT status FROM links").fetchone()["status"] == "resolved"
        assert (
            connection.execute(
                "SELECT path FROM files JOIN links ON files.id=links.target_note"
            ).fetchone()["path"]
            == "C.md"
        )
    target.with_name("C.md").unlink()
    ingest(settings, embedder)
    with connect(settings) as connection:
        assert connection.execute("SELECT status FROM links").fetchone()["status"] == "missing"
    write(settings, "C.md", "# C\n## Memory\nDurable fact.\n")
    source.write_text("# A\n[[C#Memory]]\n")
    ingest(settings, embedder)
    with connect(settings) as connection:
        assert connection.execute("SELECT status FROM links").fetchone()["status"] == "resolved"
        assert (
            connection.execute(
                "SELECT revision FROM notes JOIN files USING(id) WHERE path='A.md'"
            ).fetchone()["revision"]
            == 2
        )


def test_failed_ingestion_keeps_previous_snapshot(settings, embedder):
    original = write(settings, "A.md", "# A\nOriginal\n")
    ingest(settings, embedder)
    original.write_text("# A\nChanged\n")
    write(settings, "Z.md", "---\nunfinished")
    with pytest.raises(ValueError):
        ingest(settings, embedder)
    with connect(settings) as connection:
        assert connection.execute("SELECT markdown FROM notes").fetchone()["markdown"] == (
            "# A\nOriginal\n"
        )
        assert connection.execute("SELECT count(*) AS n FROM files").fetchone()["n"] == 1


def test_api_filters_links_and_auth(settings, embedder):
    write(settings, "themes/A.md", "---\ntags: [memory, code]\n---\n# A\n## Memory\npython code\n")
    write(settings, "themes/sub/B.md", "---\ntags: [memory]\n---\n# B\n## Item\npython\n")
    write(settings, "themes-other/C.md", "---\ntags: [code]\n---\n# C\npython\n")
    ingest(settings, embedder)
    headers = {"Authorization": "Bearer " + settings.api_token.get_secret_value()}
    with TestClient(create_app(settings, embedder)) as client:
        assert client.post("/v1/search", json={"query": "python"}).status_code == 401
        assert client.get("/openapi.json").status_code == 401
        assert client.get("/health", headers=headers).status_code == 200
        for mode in ["hybrid", "similarity"]:
            response = client.post(
                "/v1/search",
                headers=headers,
                json={
                    "query": "python",
                    "mode": mode,
                    "filters": {"folder": "themes/", "tags": ["memory", "code"]},
                },
            )
            assert response.status_code == 200, response.text
            results = response.json()["results"]
            assert results
            assert {row["path"] for row in results} == {"themes/A.md"}
            assert all(row["lines"][0] <= row["lines"][1] for row in results)
        response = client.post(
            "/v1/search",
            headers=headers,
            json={
                "query": "python",
                "filters": {"folder": "themes"},
            },
        )
        assert {row["path"] for row in response.json()["results"]} == {
            "themes/A.md",
            "themes/sub/B.md",
        }
        response = client.post(
            "/v1/resolve-link",
            headers=headers,
            json={
                "source_path": "themes/A.md",
                "link": "[[sub/B#Item|Label]]",
            },
        )
        assert response.status_code == 200
        assert response.json()["markdown"] == "## Item\npython\n"
        assert client.get("/v1/notes", headers=headers, params={"path": "themes/A.md"}).json()[
            "frontmatter"
        ]["tags"] == ["memory", "code"]
        assert (
            client.post("/v1/search", headers=headers, json={"query": "x", "top_k": 0}).status_code
            == 422
        )


def test_model_version_rebuild(settings, embedder):
    write(settings, "A.md", "# A\nA fact.\n")
    ingest(settings, embedder)
    previous_calls = embedder.calls
    embedder.version = "test-model-v2"
    assert ingest(settings, embedder)["changed"] == 1
    assert embedder.calls > previous_calls
    with connect(settings) as connection:
        assert (
            connection.execute("SELECT embedding_version FROM settings").fetchone()[
                "embedding_version"
            ]
            == "test-model-v2"
        )


def test_disappearing_corpus_never_deletes_index(settings, embedder):
    write(settings, "A.md", "# A\nA fact.\n")
    ingest(settings, embedder)
    settings.corpus_root.rename(settings.corpus_root.with_name("moved"))
    with pytest.raises(FileNotFoundError):
        ingest(settings, embedder)
    with connect(settings) as connection:
        assert connection.execute("SELECT count(*) AS n FROM notes").fetchone()["n"] == 1
