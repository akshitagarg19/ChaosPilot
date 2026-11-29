from datetime import datetime, timezone
from sqlalchemy import create_engine, event, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON, Index
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from backend.config import settings

def utc_now(): return datetime.now(timezone.utc)
engine = create_engine(settings.DATABASE_URL, connect_args={'check_same_thread':False})
@event.listens_for(engine,'connect')
def configure(connection, record):
    cursor=connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')
    cursor.execute('PRAGMA journal_mode=WAL')
    cursor.execute('PRAGMA busy_timeout=5000')
    cursor.close()
SessionLocal=sessionmaker(bind=engine, autoflush=False)
Base=declarative_base()
class Scenario(Base):
    __tablename__='scenarios'
    id=Column(Integer,primary_key=True)
    name=Column(String,unique=True,nullable=False)
    description=Column(Text)
    failure_probability=Column(Float,nullable=False)
    min_delay_ms=Column(Integer,default=0)
    max_delay_ms=Column(Integer,default=0)
    created_at=Column(DateTime,default=utc_now)
class Experiment(Base):
    __tablename__='experiments'
    id=Column(String,primary_key=True)
    name=Column(String,nullable=False)
    hypothesis=Column(Text,nullable=False)
    scenario_id=Column(Integer,ForeignKey('scenarios.id'),nullable=False)
    scenario=relationship('Scenario')
    status=Column(String,default='draft')
    seed=Column(Integer,default=42)
    total_requests=Column(Integer,default=3000)
    completed_requests=Column(Integer,default=0)
    configuration=Column(JSON,default=dict)
    flag_snapshot=Column(JSON,default=dict)
    error_message=Column(Text)
    created_at=Column(DateTime,default=utc_now)
    started_at=Column(DateTime)
    ended_at=Column(DateTime)
class RequestEvent(Base):
    __tablename__='request_events'
    id=Column(String,primary_key=True)
    experiment_id=Column(String,ForeignKey('experiments.id'),nullable=False)
    user_id=Column(String,nullable=False)
    variant=Column(String,nullable=False)
    scenario=Column(String,nullable=False)
    timestamp=Column(DateTime,default=utc_now)
    success=Column(Boolean,nullable=False)
    response_valid=Column(Boolean,nullable=False)
    latency_ms=Column(Float,nullable=False)
    retry_count=Column(Integer,default=0)
    dependency_calls=Column(Integer,default=0)
    fallback_used=Column(Boolean,default=False)
    fallback_valid=Column(Boolean)
    error_type=Column(String)
    __table_args__=(Index('ix_events_experiment_variant','experiment_id','variant'),Index('ix_events_experiment_timestamp','experiment_id','timestamp'))
def init_db(): Base.metadata.create_all(engine)
def get_db():
    with SessionLocal() as db: yield db
def seed_scenarios():
    from backend.services.failure_simulator import SCENARIOS
    with SessionLocal() as db:
        for s in SCENARIOS.values():
            if not db.query(Scenario).filter_by(name=s.name).first(): db.add(Scenario(**vars(s)))
        db.commit()
