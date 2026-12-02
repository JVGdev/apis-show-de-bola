import hashlib
import os
import secrets
import socket
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, EmailStr
from sqlalchemy import Integer, String, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = os.getenv("DB_SCHEMA", "python_schema")
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/usersdb"
)
HOSTNAME = socket.gethostname()

engine = create_async_engine(
    DATABASE_URL,
    pool_size=int(os.getenv("DB_POOL_SIZE", "10")),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "5")),
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    user: Mapped[str] = mapped_column(String(60), unique=True)
    password: Mapped[str] = mapped_column(String(128))


class UserIn(BaseModel):
    name: str
    email: EmailStr
    user: str
    password: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    user: Optional[str] = None
    password: Optional[str] = None


def hash_password(raw: str) -> str:
    salt = secrets.token_hex(8)
    return f"{salt}${hashlib.sha256((salt + raw).encode()).hexdigest()}"


def to_dict(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "user": u.user}


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        # lock para as replicas nao criarem a tabela ao mesmo tempo
        await conn.execute(text("SELECT pg_advisory_xact_lock(1001)"))
        await conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(title="Users API - Python", lifespan=lifespan)


@app.middleware("http")
async def instance_header(request, call_next):
    response = await call_next(request)
    response.headers["X-Instance"] = HOSTNAME
    return response


async def get_db():
    async with SessionLocal() as session:
        yield session


@app.get("/health")
async def health():
    return {"status": "ok", "instance": HOSTNAME}


@app.post("/users", status_code=201)
async def create_user(data: UserIn, db: AsyncSession = Depends(get_db)):
    u = User(name=data.name, email=data.email, user=data.user,
             password=hash_password(data.password))
    db.add(u)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "email ou user ja existe")
    return to_dict(u)


@app.get("/users")
async def list_users(
    limit: Optional[int] = Query(None, ge=1),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User).order_by(User.id).offset(offset)
    if limit:
        stmt = stmt.limit(limit)
    result = await db.scalars(stmt)
    return [to_dict(u) for u in result]


@app.get("/users/{user_id}")
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u:
        raise HTTPException(404, "usuario nao encontrado")
    return to_dict(u)


@app.put("/users/{user_id}")
async def update_user(user_id: int, data: UserUpdate, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u:
        raise HTTPException(404, "usuario nao encontrado")
    changes = data.model_dump(exclude_unset=True)
    if "password" in changes:
        changes["password"] = hash_password(changes["password"])
    for field, value in changes.items():
        setattr(u, field, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "email ou user ja existe")
    return to_dict(u)


@app.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, db: AsyncSession = Depends(get_db)):
    u = await db.get(User, user_id)
    if not u:
        raise HTTPException(404, "usuario nao encontrado")
    await db.delete(u)
    await db.commit()
    return Response(status_code=204)
