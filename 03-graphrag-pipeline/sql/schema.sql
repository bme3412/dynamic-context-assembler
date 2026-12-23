-- The graph for project 03: entities are nodes, edges are typed relations between them.
-- Every extracted edge points at the chunk it came from, so answers can cite their sources.
-- Idempotent: every statement can run again on an existing schema.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS graphrag;

-- Nodes. Companies carry a CIK when EDGAR's tickers file resolves them; people never do
-- (their reporting-owner CIKs live in gold/, so they can grade resolution, not drive it).
CREATE TABLE IF NOT EXISTS graphrag.entities (
    id      bigserial PRIMARY KEY,
    type    text NOT NULL CHECK (type IN ('company', 'person')),
    name    text NOT NULL,
    cik     text,
    ticker  text
);
CREATE UNIQUE INDEX IF NOT EXISTS entities_cik_key ON graphrag.entities (cik) WHERE cik IS NOT NULL;
-- The resolver's identity for an entity: 'company:<cik>', 'company:name:<key>[@parent]', 'person:<n>'.
ALTER TABLE graphrag.entities ADD COLUMN IF NOT EXISTS key text;
CREATE UNIQUE INDEX IF NOT EXISTS entities_key ON graphrag.entities (key);

CREATE TABLE IF NOT EXISTS graphrag.filings (
    accession   text PRIMARY KEY,                  -- e.g. 0001045810-24-000029
    form        text NOT NULL,                     -- 10-K, DEF 14A, ...
    filed       date NOT NULL,
    company_id  bigint NOT NULL REFERENCES graphrag.entities (id)
);

-- Character offsets point back into the filing's cleaned text.
-- The embedding is filled in phase 4; the HNSW index is built after the bulk load.
CREATE TABLE IF NOT EXISTS graphrag.chunks (
    id          text PRIMARY KEY,                  -- hash of accession + offsets
    accession   text NOT NULL REFERENCES graphrag.filings (accession),
    section     text NOT NULL,                     -- e.g. 10-K Item 1A, DEF 14A director bios
    start_char  integer NOT NULL,
    end_char    integer NOT NULL CHECK (end_char > start_char),
    text        text NOT NULL,
    embedding   vector(384)
);

CREATE TABLE IF NOT EXISTS graphrag.edges (
    id               bigserial PRIMARY KEY,
    src_id           bigint NOT NULL REFERENCES graphrag.entities (id),
    rel              text NOT NULL CHECK (rel IN (
                         'DIRECTOR_OF', 'OFFICER_OF', 'SUBSIDIARY_OF', 'COMPETES_WITH',
                         'CUSTOMER_OF', 'SUPPLIER_OF', 'AUDITED_BY')),
    dst_id           bigint NOT NULL REFERENCES graphrag.entities (id),
    props            jsonb NOT NULL DEFAULT '{}',  -- officer title, subsidiary jurisdiction, ...
    evidence         text,                         -- the quoted span the extractor gave
    source_chunk_id  text NOT NULL REFERENCES graphrag.chunks (id)
);
-- The same fact from two chunks is kept twice: both are citations. A supply link of two kinds from one chunk
-- (Samsung is Qualcomm's foundry and its memory supplier) is two facts, so the kind is part of the key.
ALTER TABLE graphrag.edges DROP CONSTRAINT IF EXISTS edges_src_id_rel_dst_id_source_chunk_id_key;
CREATE UNIQUE INDEX IF NOT EXISTS edges_fact_key
    ON graphrag.edges (src_id, rel, dst_id, source_chunk_id, (coalesce(props->>'kind', '')));
-- One hop in either direction is an index lookup.
CREATE INDEX IF NOT EXISTS edges_src_rel ON graphrag.edges (src_id, rel);
CREATE INDEX IF NOT EXISTS edges_dst_rel ON graphrag.edges (dst_id, rel);

CREATE TABLE IF NOT EXISTS graphrag.mentions (
    chunk_id      text NOT NULL REFERENCES graphrag.chunks (id),
    entity_id     bigint NOT NULL REFERENCES graphrag.entities (id),
    mention_text  text NOT NULL,
    PRIMARY KEY (chunk_id, entity_id, mention_text)
);
CREATE INDEX IF NOT EXISTS mentions_entity ON graphrag.mentions (entity_id);

-- Every surface form that resolution merged into an entity ("Dr. Lisa T. Su" -> Lisa Su).
CREATE TABLE IF NOT EXISTS graphrag.aliases (
    entity_id  bigint NOT NULL REFERENCES graphrag.entities (id),
    alias      text NOT NULL,
    PRIMARY KEY (entity_id, alias)
);
CREATE INDEX IF NOT EXISTS aliases_lower ON graphrag.aliases (lower(alias));

-- Views for querying, so a query names what it means instead of rebuilding it from src_id/dst_id
-- (text-to-SQL read SUPPLIER_OF backwards and wrote recursive CTEs without RECURSIVE).
-- Every supply link, one row per (supplier, customer, kind).
CREATE OR REPLACE VIEW graphrag.supply AS
SELECT DISTINCT src_id AS supplier_id, dst_id AS customer_id, props->>'kind' AS kind
FROM graphrag.edges WHERE rel = 'SUPPLIER_OF';

-- Every subsidiary of every company, nested ones included: a subsidiary of a subsidiary is listed under each
-- ancestor, with its own jurisdiction.
CREATE OR REPLACE VIEW graphrag.subsidiaries AS
WITH RECURSIVE s AS (
    SELECT dst_id AS parent_id, src_id AS subsidiary_id, props->>'jurisdiction' AS jurisdiction
    FROM graphrag.edges WHERE rel = 'SUBSIDIARY_OF'
    UNION
    SELECT s.parent_id, e.src_id, e.props->>'jurisdiction'
    FROM graphrag.edges e JOIN s ON e.dst_id = s.subsidiary_id
    WHERE e.rel = 'SUBSIDIARY_OF'
)
SELECT DISTINCT parent_id, subsidiary_id, jurisdiction FROM s;
