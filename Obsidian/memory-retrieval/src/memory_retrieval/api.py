import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .config import Settings
from .database import all_notes, check_version, connect
from .embeddings import Embedder
from .markdown import digest, resolve_link


class Filters(BaseModel):
    tags: list[str] = Field(default_factory=list, max_length=50)
    folder: str | None = Field(default=None, max_length=2000)
    classification: Literal["canonical", "generated", "historical", "instructions"] | None = None


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=8, ge=1, le=100)
    mode: Literal["hybrid", "similarity"] = "hybrid"
    filters: Filters = Field(default_factory=Filters)


class Link(BaseModel):
    source_path: str = Field(min_length=1, max_length=2000)
    link: str = Field(min_length=4, max_length=2000)


def search(connection, request, vector):
    filters, parameters = (
        [],
        {"vector": vector, "query": request.query, "limit": min(2000, request.top_k * 20)},
    )
    if request.filters.tags:
        filters.append("n.tags @> %(tags)s::text[]")
        parameters["tags"] = request.filters.tags
    if request.filters.folder is not None:
        folder = request.filters.folder.strip("/")
        if ".." in folder.split("/") or "\\" in folder:
            raise ValueError("Use a vault-relative folder")
        filters.append("(n.folder=%(folder)s OR n.folder LIKE %(prefix)s ESCAPE '!')")
        parameters["folder"] = folder or "."
        parameters["prefix"] = (
            (folder.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "/%")
            if folder
            else "%"
        )
    if request.filters.classification:
        filters.append("n.classification=%(classification)s")
        parameters["classification"] = request.filters.classification
    where = " AND ".join(filters) or "TRUE"
    materialized = "MATERIALIZED" if filters else "NOT MATERIALIZED"
    base = f"""
        WITH eligible AS {materialized} (
            SELECT c.*, n.title, n.tags, n.classification, n.revision, f.path
            FROM chunks c JOIN notes n ON n.id=c.note_id JOIN files f ON f.id=n.id
            WHERE {where}
        )
    """
    semantic = connection.execute(
        base
        + """SELECT id, 1-(embedding <=> %(vector)s) AS similarity
                  FROM eligible ORDER BY embedding <=> %(vector)s, id LIMIT %(limit)s""",
        parameters,
    ).fetchall()
    lexical = []
    if request.mode == "hybrid":
        lexical = connection.execute(
            base
            + """
                SELECT id FROM eligible,
                    (SELECT websearch_to_tsquery('simple',%(query)s) ||
                            websearch_to_tsquery('portuguese',%(query)s) AS q) query
                WHERE search @@ q ORDER BY ts_rank_cd(search,q) DESC, id LIMIT %(limit)s
            """,
            parameters,
        ).fetchall()
    scores, similarities = {}, {}
    for rank, row in enumerate(semantic, 1):
        similarities[row["id"]] = row["similarity"]
        scores[row["id"]] = row["similarity"] if request.mode == "similarity" else 1 / (60 + rank)
    for rank, row in enumerate(lexical, 1):
        scores[row["id"]] = scores.get(row["id"], 0) + 1 / (60 + rank)
    if not scores:
        return []
    rows = connection.execute(
        """SELECT c.id AS chunk_id,c.anchor,c.heading_path,c.start_line,c.end_line,c.text,
                  c.memory_metadata,n.title,n.tags,n.frontmatter,n.classification,n.revision,
                  f.path FROM chunks c JOIN notes n ON n.id=c.note_id
                  JOIN files f ON f.id=n.id WHERE c.id=ANY(%s)""",
        (list(scores),),
    ).fetchall()
    rows.sort(key=lambda row: (-scores[row["chunk_id"]], str(row["chunk_id"])))
    results, seen = [], set()
    for row in rows:
        key = digest(row["text"].strip().encode())
        if key in seen:
            continue
        seen.add(key)
        row["score"] = scores[row["chunk_id"]]
        row["similarity"] = similarities.get(row["chunk_id"])
        row["lines"] = [row.pop("start_line"), row.pop("end_line")]
        results.append(row)
        if len(results) == request.top_k:
            break
    return results


def create_app(settings=None, embedder=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.embedder = embedder or Embedder(settings)
        yield

    app = FastAPI(
        title="Memory Retrieval",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    bearer = HTTPBearer(auto_error=False)

    def authorize(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or not secrets.compare_digest(
            credentials.credentials.encode(), settings.api_token.get_secret_value().encode()
        ):
            raise HTTPException(401, "Invalid bearer token", headers={"WWW-Authenticate": "Bearer"})

    def database():
        with connect(settings) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            yield connection

    protected = [Depends(authorize)]

    @app.get("/openapi.json", dependencies=protected)
    def schema():
        return app.openapi()

    @app.get("/health", dependencies=protected)
    def health(connection=Depends(database)):
        try:
            state = check_version(connection, app.state.embedder)
        except ValueError as error:
            raise HTTPException(503, str(error)) from error
        return {
            "status": "ok",
            "synced_at": state["synced_at"],
            "embedding_version": state["embedding_version"],
        }

    @app.post("/v1/search", dependencies=protected)
    def similarity(request: Search, connection=Depends(database)):
        try:
            state = check_version(connection, app.state.embedder)
        except ValueError as error:
            raise HTTPException(503, str(error)) from error
        try:
            vector = app.state.embedder.query(request.query)
            results = search(connection, request, vector)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {
            "results": results,
            "mode": request.mode,
            "synced_at": state["synced_at"],
            "embedding_version": state["embedding_version"],
        }

    @app.get("/v1/notes", dependencies=protected)
    def note(path: str = Query(min_length=1, max_length=2000), connection=Depends(database)):
        row = connection.execute(
            """SELECT n.*,f.path FROM notes n JOIN files f ON f.id=n.id WHERE f.path=%s""",
            (path,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Note not found")
        row["links"] = connection.execute(
            """SELECT raw,source_line,target_path,anchor,alias,status
               FROM links WHERE source_note=%s ORDER BY source_line,id""",
            (row["id"],),
        ).fetchall()
        return row

    @app.post("/v1/resolve-link", dependencies=protected)
    def link(request: Link, connection=Depends(database)):
        try:
            result = resolve_link(all_notes(connection), request.source_path, request.link)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        if result["status"] != "resolved":
            raise HTTPException(409 if result["status"] == "ambiguous" else 404, result)
        return result

    return app
