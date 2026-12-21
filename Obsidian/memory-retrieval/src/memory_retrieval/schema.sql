CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS settings (
    singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    corpus_root TEXT NOT NULL,
    embedding_version TEXT NOT NULL,
    schema_version INT NOT NULL DEFAULT 1,
    synced_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS files (
    id UUID PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    media_type TEXT NOT NULL,
    hash TEXT NOT NULL,
    mtime TIMESTAMPTZ NOT NULL,
    size BIGINT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id UUID PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
    folder TEXT NOT NULL,
    title TEXT NOT NULL,
    tags TEXT[] NOT NULL,
    aliases TEXT[] NOT NULL,
    frontmatter JSONB NOT NULL,
    markdown TEXT NOT NULL,
    classification TEXT NOT NULL,
    anchors JSONB NOT NULL,
    revision BIGINT NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY,
    note_id UUID NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    ordinal INT NOT NULL,
    heading_path TEXT[] NOT NULL,
    anchor TEXT NOT NULL,
    start_line INT NOT NULL,
    end_line INT NOT NULL,
    text TEXT NOT NULL,
    hash TEXT NOT NULL,
    memory_metadata TEXT,
    embedding VECTOR(384) NOT NULL,
    search TSVECTOR NOT NULL,
    UNIQUE(note_id, ordinal)
);
CREATE TABLE IF NOT EXISTS links (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_note UUID NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    source_line INT NOT NULL,
    raw TEXT NOT NULL,
    target_path TEXT NOT NULL,
    target_note UUID REFERENCES notes(id) ON DELETE SET NULL,
    anchor TEXT NOT NULL,
    alias TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_search_idx ON chunks USING gin (search);
CREATE INDEX IF NOT EXISTS notes_tags_idx ON notes USING gin (tags);
CREATE INDEX IF NOT EXISTS notes_folder_idx ON notes (folder text_pattern_ops);
CREATE INDEX IF NOT EXISTS files_path_idx ON files (path text_pattern_ops);
CREATE INDEX IF NOT EXISTS links_source_idx ON links (source_note);
CREATE INDEX IF NOT EXISTS links_target_idx ON links (target_note);
CREATE INDEX IF NOT EXISTS chunks_hash_idx ON chunks (hash);
