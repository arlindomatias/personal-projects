import mimetypes
import os
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from psycopg.types.json import Jsonb

from .database import all_notes, connect, initialize
from .markdown import chunk_note, digest, parse_note, resolve_link


def scan(root):
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("CORPUS_ROOT must be a directory")
    inventory = []

    def fail(error):
        raise error

    for directory, folders, names in os.walk(root, onerror=fail, followlinks=False):
        folders[:] = sorted(
            name
            for name in folders
            if name != ".git" and not (root / directory / name).is_symlink()
        )
        for name in sorted(names):
            path = root / directory / name
            if name == ".git" or path.is_symlink() or not path.is_file():
                continue
            before = path.stat()
            content = path.read_bytes()
            after = path.stat()
            if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
                raise RuntimeError("Corpus changed during scanning; retry ingestion")
            relative = path.relative_to(root).as_posix()
            inventory.append(
                {
                    "id": uuid5(NAMESPACE_URL, relative),
                    "path": relative,
                    "hash": digest(content),
                    "size": len(content),
                    "mtime": datetime.fromtimestamp(after.st_mtime, UTC),
                    "media_type": mimetypes.guess_type(name)[0] or "application/octet-stream",
                    "markdown": content.decode("utf-8") if path.suffix.lower() == ".md" else None,
                }
            )
    return inventory


def ingest(settings, embedder):
    initialize(settings)
    root = str(settings.corpus_root.expanduser().resolve(strict=True))
    with connect(settings) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(731906)")
        previous = connection.execute("SELECT * FROM settings").fetchone()
        if previous and previous["corpus_root"] != root:
            raise ValueError("Database belongs to another corpus")
        rebuild = previous and previous["embedding_version"] != embedder.version
        inventory = scan(settings.corpus_root)
        existing = {
            row["path"]: row for row in connection.execute("SELECT * FROM files").fetchall()
        }
        cached = (
            {}
            if rebuild
            else {
                row["hash"]: row["embedding"]
                for row in connection.execute("SELECT hash, embedding FROM chunks").fetchall()
            }
        )
        changed = 0
        for file in inventory:
            old = existing.get(file["path"])
            if old and old["hash"] == file["hash"] and not rebuild:
                if old["mtime"] != file["mtime"]:
                    connection.execute(
                        "UPDATE files SET mtime=%s WHERE id=%s", (file["mtime"], file["id"])
                    )
                continue
            changed += 1
            connection.execute(
                """INSERT INTO files (id, path, hash, size, mtime, media_type, status)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (id) DO UPDATE SET hash=excluded.hash, size=excluded.size,
                   mtime=excluded.mtime, media_type=excluded.media_type, status=excluded.status""",
                (
                    file["id"],
                    file["path"],
                    file["hash"],
                    file["size"],
                    file["mtime"],
                    file["media_type"],
                    "indexed" if file["markdown"] is not None else "inventory",
                ),
            )
            if file["markdown"] is None:
                continue
            note = parse_note(file["path"], file["markdown"])
            connection.execute(
                """INSERT INTO notes
                   (id,folder,title,tags,aliases,frontmatter,markdown,classification,anchors)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (id) DO UPDATE SET folder=excluded.folder,title=excluded.title,
                   tags=excluded.tags,aliases=excluded.aliases,frontmatter=excluded.frontmatter,
                   markdown=excluded.markdown,classification=excluded.classification,
                   anchors=excluded.anchors,revision=notes.revision+1""",
                (
                    file["id"],
                    note["folder"],
                    note["title"],
                    note["tags"],
                    note["aliases"],
                    Jsonb(note["frontmatter"]),
                    note["markdown"],
                    note["classification"],
                    Jsonb(note["anchors"]),
                ),
            )
            chunks = chunk_note(note, embedder.tokenizer)
            missing = {
                chunk["hash"]: chunk["embedding_text"]
                for chunk in chunks
                if chunk["hash"] not in cached
            }
            if missing:
                cached.update(zip(missing, embedder.embed(list(missing.values())), strict=True))
            connection.execute("DELETE FROM chunks WHERE note_id=%s", (file["id"],))
            for chunk in chunks:
                connection.execute(
                    """INSERT INTO chunks
                       (id,note_id,ordinal,heading_path,anchor,start_line,end_line,text,hash,
                        memory_metadata,embedding,search)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                               to_tsvector('simple',%s) || to_tsvector('portuguese',%s))""",
                    (
                        uuid5(file["id"], str(chunk["ordinal"])),
                        file["id"],
                        chunk["ordinal"],
                        chunk["heading_path"],
                        chunk["anchor"],
                        chunk["start_line"],
                        chunk["end_line"],
                        chunk["text"],
                        chunk["hash"],
                        chunk["memory_metadata"],
                        cached[chunk["hash"]],
                        chunk["embedding_text"],
                        chunk["embedding_text"],
                    ),
                )
        current = {file["path"] for file in inventory}
        removed = set(existing) - current
        for path in removed:
            connection.execute("DELETE FROM files WHERE path=%s", (path,))
        notes = all_notes(connection)
        connection.execute("DELETE FROM links")
        for note in notes:
            parsed = parse_note(note["path"], note["markdown"])
            for link in parsed["links"]:
                resolved = resolve_link(notes, note["path"], link["raw"])
                connection.execute(
                    """INSERT INTO links
                       (source_note,source_line,raw,target_path,target_note,anchor,alias,status)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        note["id"],
                        link["source_line"],
                        link["raw"],
                        resolved["target_path"],
                        resolved.get("target_note"),
                        resolved["anchor"],
                        resolved["alias"],
                        resolved["status"],
                    ),
                )
        final = scan(settings.corpus_root)
        if {f["path"]: f["hash"] for f in final} != {f["path"]: f["hash"] for f in inventory}:
            raise RuntimeError("Corpus changed during ingestion; retry ingestion")
        connection.execute(
            """INSERT INTO settings (corpus_root,embedding_version,synced_at)
               VALUES (%s,%s,now()) ON CONFLICT(singleton) DO UPDATE SET
               embedding_version=excluded.embedding_version,synced_at=excluded.synced_at""",
            (root, embedder.version),
        )
        return {
            "files": len(inventory),
            "notes": len(notes),
            "changed": changed,
            "deleted": len(removed),
        }
