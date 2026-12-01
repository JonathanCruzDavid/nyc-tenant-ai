"""Postgres (Neon) access: one table holds text, vector and keyword index."""

import psycopg
from pgvector.psycopg import register_vector

from .config import EMBED_DIM, get_settings, require

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    id            text PRIMARY KEY,
    law_id        text NOT NULL,
    law_name      text NOT NULL,
    location_id   text NOT NULL,
    section_title text NOT NULL,
    active_date   date,
    chunk_index   int  NOT NULL,
    url           text NOT NULL,
    text          text NOT NULL,
    embedding     vector({EMBED_DIM}) NOT NULL,
    -- Keyword index, kept in sync by Postgres itself.
    tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED
);

-- Whole sections, looked up by id after chunk search (parent-document retrieval).
CREATE TABLE IF NOT EXISTS sections (
    id            text PRIMARY KEY,   -- "GOB:7-108"
    law_id        text NOT NULL,
    location_id   text NOT NULL,
    section_title text NOT NULL,
    url           text NOT NULL,
    text          text NOT NULL
);

CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);
"""


def connect() -> psycopg.Connection:
    """A single connection (scripts). The pgvector extension is created by create_schema()."""
    url = require(get_settings().database_url, "DATABASE_URL")
    conn = psycopg.connect(url, autocommit=True)
    register_vector(conn)
    return conn


def make_pool(min_size: int = 1, max_size: int = 5):
    """Connection pool for the web API: reuses TLS connections to Neon instead of opening
    several per question.

    `check` tests each connection before handing it out (a quick round trip). Neon closes idle
    connections and suspends its compute when idle, so without it the first visitor after a quiet
    spell could get a dead connection and a 503."""
    from psycopg_pool import ConnectionPool

    url = require(get_settings().database_url, "DATABASE_URL")
    return ConnectionPool(url, min_size=min_size, max_size=max_size, open=True,
                          kwargs={"autocommit": True}, configure=register_vector,
                          check=ConnectionPool.check_connection)


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
