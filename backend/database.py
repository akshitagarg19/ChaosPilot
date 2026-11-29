from datetime import datetime, timezone

from sqlalchemy import (
    create_engine,
    event,
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Index
)

from sqlalchemy.orm import (
    declarative_base,
    sessionmaker,
    relationship
)

from backend.config import settings


def utc_now():
    return datetime.now(timezone.utc)


engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False}
    if settings.DATABASE_URL.startswith("sqlite")
    else {}
)


if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text)

    failure_probability = Column(Float, nullable=False)
    min_delay_ms = Column(Integer, default=0)
    max_delay_ms = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), default=utc_now)

    experiments = relationship(
        "Experiment",
        back_populates="scenario"
    )


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    hypothesis = Column(Text, nullable=False)

    scenario_id = Column(
        Integer,
        ForeignKey("scenarios.id"),
        nullable=False
    )

    status = Column(String(30), default="draft", nullable=False)
    seed = Column(Integer, default=42)
    total_requests = Column(Integer, default=3000)
    completed_requests = Column(Integer, default=0)

    configuration = Column(JSON, default=dict)
    flag_snapshot = Column(JSON, default=dict)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now)
    started_at = Column(DateTime(timezone=True), nullable=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    scenario = relationship(
        "Scenario",
        back_populates="experiments"
    )

    events = relationship(
        "RequestEvent",
        back_populates="experiment"
    )


class RequestEvent(Base):
    __tablename__ = "request_events"

    id = Column(String(36), primary_key=True)

    experiment_id = Column(
        String(36),
        ForeignKey("experiments.id"),
        nullable=False
    )

    user_id = Column(String(100), nullable=False)
    variant = Column(String(50), nullable=False)
    scenario = Column(String(100), nullable=False)

    timestamp = Column(DateTime(timezone=True), default=utc_now)

    success = Column(Boolean, nullable=False)
    response_valid = Column(Boolean, nullable=False)
    latency_ms = Column(Float, nullable=False)

    retry_count = Column(Integer, default=0)
    dependency_calls = Column(Integer, default=0)

    fallback_used = Column(Boolean, default=False)
    fallback_valid = Column(Boolean, nullable=True)

    error_type = Column(String(100), nullable=True)

    experiment = relationship(
        "Experiment",
        back_populates="events"
    )

    __table_args__ = (
        Index(
            "ix_events_experiment_variant",
            "experiment_id",
            "variant"
        ),
        Index(
            "ix_events_experiment_timestamp",
            "experiment_id",
            "timestamp"
        ),
    )


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()

def seed_scenarios():
    from backend.services.failure_simulator import SCENARIOS

    with SessionLocal() as db:
        for config in SCENARIOS.values():

            existing = db.query(Scenario).filter(
                Scenario.name == config.name
            ).first()

            if existing is None:
                db.add(
                    Scenario(
                        name=config.name,
                        description=config.description,
                        failure_probability=(
                            config.failure_probability
                        ),
                        min_delay_ms=config.min_delay_ms,
                        max_delay_ms=config.max_delay_ms
                    )
                )

        db.commit()