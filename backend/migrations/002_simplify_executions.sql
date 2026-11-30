-- Cambio solicitado: colección compartida, descripción y ceros expandidos.
-- Bloquear escrituras mientras se comprueba y modifica la unicidad.
LOCK TABLE tomography.executions IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
    IF EXISTS (SELECT sha256 FROM tomography.executions GROUP BY sha256 HAVING count(*) > 1) THEN
        RAISE EXCEPTION 'Hay huellas repetidas entre los antiguos ámbitos. Resolverlas explícitamente antes de aplicar 002; no se eliminó ninguna fila.';
    END IF;
END $$;

DROP POLICY executions_read_scope ON tomography.executions;
DROP POLICY executions_insert_scope ON tomography.executions;
ALTER TABLE tomography.executions NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tomography.executions DISABLE ROW LEVEL SECURITY;
-- El esquema sigue privado y el rol de la API conserva solo SELECT e INSERT.
ALTER TABLE tomography.executions DROP CONSTRAINT executions_scope_sha256_unique;
DROP INDEX tomography.executions_scope_uploaded_idx;
ALTER TABLE tomography.executions
    DROP COLUMN scope_id,
    DROP COLUMN contract_version,
    DROP COLUMN source_format,
    DROP COLUMN profile;
ALTER TABLE tomography.executions RENAME COLUMN provenance TO description;
ALTER TABLE tomography.executions DROP CONSTRAINT executions_provenance_check;
ALTER TABLE tomography.executions
    ALTER COLUMN description SET DEFAULT '',
    ADD CONSTRAINT executions_description_length CHECK (length(description) <= 1000),
    ADD CONSTRAINT executions_sha256_unique UNIQUE (sha256);
CREATE INDEX executions_uploaded_idx ON tomography.executions (uploaded_at DESC, id DESC);
