CREATE SCHEMA IF NOT EXISTS tomography;
REVOKE ALL ON SCHEMA tomography FROM PUBLIC;

CREATE TABLE tomography.executions (
    id uuid PRIMARY KEY,
    scope_id text NOT NULL CHECK (length(scope_id) BETWEEN 1 AND 100),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    filename text NOT NULL CHECK (length(filename) BETWEEN 1 AND 255),
    display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 200),
    provenance text NOT NULL CHECK (length(provenance) BETWEEN 1 AND 1000),
    uploaded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    original_bytes bytea NOT NULL CHECK (octet_length(original_bytes) BETWEEN 1 AND 1048576),
    original_json jsonb NOT NULL CHECK (jsonb_typeof(original_json) = 'object'),
    normalized_json jsonb NOT NULL CHECK (jsonb_typeof(normalized_json) = 'object'),
    contract_version text NOT NULL,
    source_format text NOT NULL CHECK (source_format IN ('historical', 'current')),
    profile text NOT NULL,
    expanded_zeros jsonb NOT NULL CHECK (jsonb_typeof(expanded_zeros) = 'object'),
    warnings jsonb NOT NULL CHECK (jsonb_typeof(warnings) = 'array'),
    CONSTRAINT executions_scope_sha256_unique UNIQUE (scope_id, sha256),
    CONSTRAINT executions_original_hash CHECK (encode(sha256(original_bytes), 'hex') = sha256)
);
CREATE INDEX executions_scope_uploaded_idx
    ON tomography.executions (scope_id, uploaded_at DESC, id DESC);

REVOKE ALL ON tomography.executions FROM PUBLIC;
ALTER TABLE tomography.executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tomography.executions FORCE ROW LEVEL SECURITY;
CREATE POLICY executions_read_scope ON tomography.executions FOR SELECT
    USING (scope_id = current_setting('app.scope', true));
CREATE POLICY executions_insert_scope ON tomography.executions FOR INSERT
    WITH CHECK (scope_id = current_setting('app.scope', true));
-- El migrador concede SELECT/INSERT al rol de la API; nunca UPDATE, DELETE ni DDL.
