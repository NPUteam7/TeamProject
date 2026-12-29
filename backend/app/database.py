
import os

from dotenv import load_dotenv

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from sqlalchemy.orm import (
    DeclarativeBase,
    sessionmaker
)


load_dotenv()


# PostgreSQL 연결 정보
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME")
)


# 데이터베이스 연결 엔진
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10
)


# 데이터베이스 세션 생성
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


# ORM 모델의 공통 부모 클래스
class Base(DeclarativeBase):
    pass


# FastAPI 의존성 주입용 함수
def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()
