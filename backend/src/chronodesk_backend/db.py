"""Postgres tables. All timestamps are stored in UTC (timestamptz)."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    Index,
    MetaData,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    func,
    inspect,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, REAL

from chronodesk_backend.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
metadata = MetaData()

# Feature 1: one row per news article. Enrichment columns are filled later by LangChain.
articles = Table(
    "articles",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("url", Text, nullable=False, unique=True),
    Column("source", String(64), nullable=False),
    Column("title", Text, nullable=False),
    Column("rss_summary", Text),  # short description from the feed, not the full article
    Column("published_at", DateTime(timezone=True), nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    # --- filled by enrich/ (Feature 1) ---
    # Step 1, tagger.py (English, LLM_MODEL)
    Column("summary", Text),
    Column("coins", ARRAY(String(16))),
    Column("sentiment", String(16)),
    Column("event_type", String(32)),
    Column("enriched_at", DateTime(timezone=True)),
    Column("enrich_attempts", SmallInteger, nullable=False, server_default="0"),
    # Step 2, translate.py (Thai, TRANSLATE_MODEL). NULL = show English.
    Column("title_th", Text),
    Column("summary_th", Text),
    Column("translated_at", DateTime(timezone=True)),
    Column("translate_attempts", SmallInteger, nullable=False, server_default="0"),
    # Step 3, dedupe.py (EMBED_MODEL). Same cluster_id = same story.
    Column("embedding", ARRAY(REAL)),
    Column("cluster_id", BigInteger),
    # Step 4, entities.py (LLM_MODEL): named things and up to 3 facts, for the graph.
    # entities: [{"name", "type"}]; facts: [{"subject", "relation", "object"}]
    Column("entities", JSONB),
    Column("facts", JSONB),
    Column("entities_at", DateTime(timezone=True)),
    Column("entity_attempts", SmallInteger, nullable=False, server_default="0"),
    # Step 5, graph/sync.py: copied into Neo4j (Feature 3). NULL = not yet.
    Column("graph_synced_at", DateTime(timezone=True)),
    Index("ix_articles_published_at", "published_at"),
    Index("ix_articles_cluster_id", "cluster_id"),
)

# Feature 2: one row per option contract per hourly snapshot.
options_snapshots = Table(
    "options_snapshots",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("snapshot_at", DateTime(timezone=True), nullable=False),
    Column("instrument_name", String(48), nullable=False),
    Column("currency", String(8), nullable=False),
    Column("expiry", Date, nullable=False),
    Column("strike", Float, nullable=False),
    Column("option_type", String(1), nullable=False),  # C or P
    Column("open_interest", Float),  # in contracts (1 contract = 1 BTC on Deribit)
    Column("volume", Float),  # 24h, in contracts
    Column("volume_usd", Float),
    Column("mark_price", Float),  # in BTC
    Column("mark_iv", Float),
    Column("bid_price", Float),
    Column("ask_price", Float),
    Column("underlying_price", Float),
    UniqueConstraint("snapshot_at", "instrument_name", name="uq_snapshot_instrument"),
    Index("ix_options_snapshot_at", "snapshot_at"),
    Index("ix_options_expiry_snapshot", "expiry", "snapshot_at"),
)

# Feature 4: one market brief per Bangkok day, kept forever. Re-running a day replaces it.
briefs = Table(
    "briefs",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("brief_date", Date, nullable=False, unique=True),  # Asia/Bangkok day
    # ok | no_ai (Ollama off, template text) | no_news (nothing new in the window)
    Column("status", String(16), nullable=False),
    # false = written before 07:00 Bangkok, so the window stops at that moment
    Column("complete", Boolean, nullable=False, server_default="false"),
    Column("window_start", DateTime(timezone=True), nullable=False),
    Column("window_end", DateTime(timezone=True), nullable=False),
    Column("content", JSONB, nullable=False),  # see agents/brief.py: assemble()
    Column("generated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("attempts", SmallInteger, nullable=False, server_default="1"),
    Column("duration_s", Float),
)


def _add_missing_columns() -> None:
    """create_all() never changes an existing table, so add new columns here.
    Small stand-in for a migration tool (Alembic) while the schema is young."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                ddl = f'ALTER TABLE {table.name} ADD COLUMN IF NOT EXISTS "{col.name}" {col.type.compile(dialect=engine.dialect)}'
                if col.server_default is not None:
                    ddl += f" DEFAULT {col.server_default.arg}"
                if not col.nullable:
                    ddl += " NOT NULL"
                conn.execute(text(ddl))
    for table in metadata.sorted_tables:
        for index in table.indexes:
            index.create(engine, checkfirst=True)


def init_db() -> None:
    """Create tables if they do not exist yet, then add any new columns."""
    metadata.create_all(engine)
    _add_missing_columns()
