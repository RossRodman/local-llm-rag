-- Keyword search over the passages, next to the vector search.
--
-- 'english' stems words (layers -> layer) and drops stop words. Text in other
-- languages is still split into words and lowercased, just not stemmed.
ALTER TABLE chunks
    ADD COLUMN tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED;

CREATE INDEX chunks_tsv_idx ON chunks USING gin (tsv);

-- Searches only use passages made with the current embedding model.
CREATE INDEX documents_index_version_idx ON documents (index_version);
