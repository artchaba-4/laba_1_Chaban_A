"""Маршрути для роботи з категоріями повідомлень."""

import logging
import sqlite3
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from labs.lab03 import repository
from labs.lab03.repository import ConflictError, NotFoundError
from labs.lab03.schemas import CategoryCreate, CategoryRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Отримати список усіх категорій",
)
def get_categories() -> list[dict]:
    """Повернути всі категорії, відсортовані за зростанням id."""
    try:
        return repository.list_categories()
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час отримання категорій: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час читання категорій.",
        ) from exc


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Категорія з такою назвою вже існує"}},
    summary="Створити нову категорію",
)
def create_category(payload: CategoryCreate) -> dict:
    """Створити категорію джерела повідомлень."""
    try:
        return repository.create_category(payload)
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час створення категорії: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час створення категорії.",
        ) from exc


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"description": "Категорію не знайдено"},
        409: {"description": "Категорія містить прив'язані записи"},
    },
    summary="Видалити порожню категорію",
)
def delete_category(
    category_id: Annotated[int, Path(gt=0, description="Ідентифікатор категорії")],
) -> None:
    """Видалити категорію, якщо до неї не прив'язано жодного запису."""
    try:
        repository.delete_category(category_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час видалення категорії: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час видалення категорії.",
        ) from exc
