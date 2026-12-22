-- Runs once, when the pgdata volume is first created.
CREATE EXTENSION IF NOT EXISTS vector;

-- One schema per project so they never collide.
CREATE SCHEMA IF NOT EXISTS hybrid_search;   -- project 02
CREATE SCHEMA IF NOT EXISTS graphrag;        -- project 03 (tables: 03-graphrag-pipeline/sql/schema.sql)
CREATE SCHEMA IF NOT EXISTS mcp_demo;        -- project 08
