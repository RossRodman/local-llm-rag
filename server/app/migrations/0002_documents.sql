-- The PDFs in the documents folder, one row per file.
CREATE TABLE documents (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Relative to the documents folder, with forward slashes.
    path          text NOT NULL UNIQUE,
    sha256        text NOT NULL,
    size_bytes    bigint NOT NULL,
    -- Size and modification time tell a changed file without reading it.
    mtime_ns      bigint NOT NULL,
    title         text,
    pages         integer NOT NULL DEFAULT 0,
    status        text NOT NULL CHECK (status IN ('indexed', 'failed')),
    error         text,
    -- The embedding model and chunking the passages were made with; when the
    -- settings change, the file is indexed again.
    index_version text NOT NULL,
    chunk_count   integer NOT NULL DEFAULT 0,
    indexed_at    timestamptz NOT NULL DEFAULT now()
);

-- Passages of a document, with the pages they come from and their embedding.
-- The vector has no fixed dimension, so any embedding model fits.
CREATE TABLE chunks (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id bigint NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    ordinal     integer NOT NULL,
    page_start  integer NOT NULL,
    page_end    integer NOT NULL,
    text        text NOT NULL,
    embedding   vector NOT NULL,
    UNIQUE (document_id, ordinal),
    CHECK (page_start >= 1 AND page_end >= page_start)
);
