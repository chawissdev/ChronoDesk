"""Postgres tables. All timestamps are stored in UTC (timestamptz)."""

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Float,
    Index,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY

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
    # --- filled by enrich/ (Feature 1, week 2) ---
    Column("summary", Text),
    Column("coins", ARRAY(String(16))),
    Column("sentiment", String(16)),
    Column("event_type", String(32)),
    Column("cluster_id", BigInteger),
    Index("ix_articles_published_at", "published_at"),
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


def init_db() -> None:
    """Create tables if they do not exist yet."""
    metadata.create_all(engine)
