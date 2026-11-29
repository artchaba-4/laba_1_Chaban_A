"""Головний модуль FastAPI-застосунку для Лабораторної роботи №3."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from labs.lab03.config import APP_DESCRIPTION, APP_TITLE, APP_VERSION, THRESHOLD, UNIT
from labs.lab03.database import initialize_database
from labs.lab03.routers import categories, records
from labs.lab03.schemas import PingResponse, StudentResponse
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Створити таблиці бази даних під час запуску застосунку."""
    initialize_database()
    yield


app = FastAPI(
    title=APP_TITLE,
    description=(
        f"{APP_DESCRIPTION}\n\n"
        f"- **Одиниця вимірювання:** `{UNIT}`\n"
        f"- **Поріг реагування:** `{THRESHOLD} {UNIT}`"
    ),
    version=APP_VERSION,
    lifespan=lifespan,
)

app.include_router(categories.router)
app.include_router(records.router)


@app.get(
    "/ping",
    response_model=PingResponse,
    tags=["System"],
    summary="Перевірка доступності API",
)
def ping() -> dict[str, str]:
    """Перевірити працездатність вебсервісу."""
    return {"status": "ok"}


@app.get(
    "/student",
    response_model=StudentResponse,
    tags=["System"],
    summary="Отримати інформацію про студента",
)
def get_student_info() -> dict[str, str | int]:
    """Повернути ПІБ, групу та номер варіанта з shared/student.py."""
    return {
        "student_name": STUDENT_NAME,
        "group_name": GROUP_NAME,
        "variant_number": VARIANT_NUMBER,
    }
