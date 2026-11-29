"""Маршрути для CRUD-операцій та пакетного додавання записів вимірювань."""

import logging
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Path, Query, status

from labs.lab03 import repository
from labs.lab03.config import MAX_BULK_ITEMS, MIN_VALUE, AllowedStatus
from labs.lab03.repository import ConflictError, NotFoundError
from labs.lab03.schemas import RecordCreate, RecordRead, RecordReplace

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/records", tags=["Records"])


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Отримати список записів із фільтрацією та пагінацією",
)
def get_records(
    category_id: Annotated[
        int | None, Query(gt=0, description="Фільтр за ID категорії")
    ] = None,
    status_filter: Annotated[
        AllowedStatus | None,
        Query(alias="status", description="Фільтр за статусом"),
    ] = None,
    min_value: Annotated[
        float | None,
        Query(
            ge=MIN_VALUE, allow_inf_nan=False, description="Мінімальна тривалість (хв)"
        ),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=120, description="Пошук підрядка у title"),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Кількість записів на сторінку")
    ] = 20,
    offset: Annotated[int, Query(ge=0, description="Зсув вибірки")] = 0,
) -> list[dict]:
    """Повернути відфільтрований список записів, відсортований за id."""
    try:
        return repository.list_records(
            category_id=category_id,
            status=status_filter,
            min_value=min_value,
            q=q,
            limit=limit,
            offset=offset,
        )
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час вибірки записів: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час читання записів.",
        ) from exc


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    responses={404: {"description": "Запис не знайдено"}},
    summary="Отримати окремий запис за id",
)
def get_record(
    record_id: Annotated[int, Path(gt=0, description="Ідентифікатор запису")],
) -> dict:
    """Повернути детальну інформацію про запис за його ідентифікатором."""
    try:
        return repository.get_record_by_id(record_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час читання запису: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час читання запису.",
        ) from exc


@router.post(
    "",
    response_model=RecordRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Вказану категорію не знайдено"},
        409: {"description": "Запис із таким кодом уже існує"},
    },
    summary="Створити новий запис вимірювання",
)
def create_record(payload: RecordCreate) -> dict:
    """Створити новий запис у базі даних."""
    try:
        return repository.create_record(payload)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час створення запису: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час створення запису.",
        ) from exc


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    responses={
        404: {"description": "Запис або категорію не знайдено"},
        409: {"description": "Запис із таким кодом уже існує"},
    },
    summary="Повністю замінити поля наявного запису",
)
def replace_record(
    record_id: Annotated[int, Path(gt=0, description="Ідентифікатор запису")],
    payload: RecordReplace,
) -> dict:
    """Оновити всі змінювані поля запису за id."""
    try:
        return repository.replace_record(record_id, payload)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час оновлення запису: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час оновлення запису.",
        ) from exc


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "Запис не знайдено"}},
    summary="Видалити запис",
)
def delete_record(
    record_id: Annotated[int, Path(gt=0, description="Ідентифікатор запису")],
) -> None:
    """Видалити запис із бази даних за його id."""
    try:
        repository.delete_record(record_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час видалення запису: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час видалення запису.",
        ) from exc


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Одну з вказаних категорій не знайдено"},
        409: {"description": "Виявлено дублікат коду в пакеті або в базі"},
    },
    summary="Пакетне створення записів у межах однієї транзакції",
)
def bulk_create_records(
    items: Annotated[
        list[RecordCreate],
        Body(
            min_length=1,
            max_length=MAX_BULK_ITEMS,
            description="Список записів (1..100)",
        ),
    ],
) -> list[dict]:
    """Атомарно зберегти пакет записів; за будь-якої помилки скасувати весь пакет."""
    try:
        return repository.bulk_create_records(items)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Помилка бази даних під час пакетного додавання: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Внутрішня помилка сервера під час пакетного збереження.",
        ) from exc
