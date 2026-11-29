"""Шар доступу до даних SQLite (параметризовані SQL-запити та транзакції)."""

import sqlite3
from contextlib import closing

from labs.lab03.database import get_connection
from labs.lab03.schemas import CategoryCreate, RecordCreate, RecordReplace


class NotFoundError(Exception):
    """Ресурс не знайдено у базі даних."""


class ConflictError(Exception):
    """Конфлікт унікальності або посилальної цілісності."""


def _handle_record_integrity_error(
    connection: sqlite3.Connection,
    category_id: int,
    exc: sqlite3.IntegrityError,
) -> None:
    """Розрізнити порушення зовнішнього ключа (404) та унікальності (409)."""
    msg = str(exc).lower()
    if "foreign key" in msg:
        raise NotFoundError(f"Категорію з id={category_id} не знайдено.") from exc

    cat_exists = connection.execute(
        "SELECT 1 FROM categories WHERE id = ?",
        (category_id,),
    ).fetchone()
    if not cat_exists:
        raise NotFoundError(f"Категорію з id={category_id} не знайдено.") from exc

    raise ConflictError("Запис із таким кодом (code) уже існує.") from exc


def list_categories() -> list[dict]:
    """Отримати список усіх категорій за зростанням id."""
    with closing(get_connection()) as connection:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def create_category(payload: CategoryCreate) -> dict:
    """Створити нову категорію."""
    with closing(get_connection()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name) VALUES (?)",
                    (payload.name,),
                )
                category_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Категорія '{payload.name}' уже існує.") from exc

        row = connection.execute(
            "SELECT id, name FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        return dict(row)


def delete_category(category_id: int) -> None:
    """Видалити порожню категорію за id."""
    with closing(get_connection()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM categories WHERE id = ?",
                    (category_id,),
                )
                if cursor.rowcount == 0:
                    raise NotFoundError(f"Категорію з id={category_id} не знайдено.")
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                f"Неможливо видалити категорію id={category_id}, оскільки вона містить записи."
            ) from exc


def get_record_by_id(record_id: int) -> dict:
    """Отримати один запис разом із назвою категорії через JOIN."""
    with closing(get_connection()) as connection:
        row = connection.execute(
            """
            SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, r.value, r.status
            FROM records r
            JOIN categories c ON r.category_id = c.id
            WHERE r.id = ?
            """,
            (record_id,),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Запис з id={record_id} не знайдено.")
        return dict(row)


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    """Отримати список записів із фільтрами та пагінацією."""
    conditions: list[str] = []
    params: list[object] = []

    if category_id is not None:
        conditions.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        conditions.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        conditions.append("instr(r.title, ?) > 0")
        params.append(q)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    query = f"""
        SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, r.value, r.status
        FROM records r
        JOIN categories c ON r.category_id = c.id
        {where_clause}
        ORDER BY r.id ASC
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])

    with closing(get_connection()) as connection:
        rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def create_record(payload: RecordCreate) -> dict:
    """Додати новий запис у базу даних."""
    with closing(get_connection()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    """
                    INSERT INTO records (code, title, category_id, value, status)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        payload.code,
                        payload.title,
                        payload.category_id,
                        payload.value,
                        payload.status,
                    ),
                )
                record_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            _handle_record_integrity_error(connection, payload.category_id, exc)

        row = connection.execute(
            """
            SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, r.value, r.status
            FROM records r
            JOIN categories c ON r.category_id = c.id
            WHERE r.id = ?
            """,
            (record_id,),
        ).fetchone()
        return dict(row)


def replace_record(record_id: int, payload: RecordReplace) -> dict:
    """Повністю оновити змінювані поля наявного запису."""
    with closing(get_connection()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    """
                    UPDATE records
                    SET code = ?, title = ?, category_id = ?, value = ?, status = ?
                    WHERE id = ?
                    """,
                    (
                        payload.code,
                        payload.title,
                        payload.category_id,
                        payload.value,
                        payload.status,
                        record_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise NotFoundError(f"Запис з id={record_id} не знайдено.")
        except sqlite3.IntegrityError as exc:
            _handle_record_integrity_error(connection, payload.category_id, exc)

        row = connection.execute(
            """
            SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, r.value, r.status
            FROM records r
            JOIN categories c ON r.category_id = c.id
            WHERE r.id = ?
            """,
            (record_id,),
        ).fetchone()
        return dict(row)


def delete_record(record_id: int) -> None:
    """Видалити запис за id."""
    with closing(get_connection()) as connection, connection:
        cursor = connection.execute(
            "DELETE FROM records WHERE id = ?",
            (record_id,),
        )
        if cursor.rowcount == 0:
            raise NotFoundError(f"Запис з id={record_id} не знайдено.")


def bulk_create_records(items: list[RecordCreate]) -> list[dict]:
    """Пакетне атомарне додавання записів у межах однієї транзакції."""
    created_ids: list[int] = []
    with closing(get_connection()) as connection:
        try:
            with connection:
                for item in items:
                    try:
                        cursor = connection.execute(
                            """
                            INSERT INTO records (code, title, category_id, value, status)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (
                                item.code,
                                item.title,
                                item.category_id,
                                item.value,
                                item.status,
                            ),
                        )
                        created_ids.append(int(cursor.lastrowid))
                    except sqlite3.IntegrityError as exc:
                        _handle_record_integrity_error(
                            connection, item.category_id, exc
                        )
        except (NotFoundError, ConflictError):
            raise

        placeholders = ", ".join("?" for _ in created_ids)
        rows = connection.execute(
            f"""
            SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, r.value, r.status
            FROM records r
            JOIN categories c ON r.category_id = c.id
            WHERE r.id IN ({placeholders})
            ORDER BY r.id ASC
            """,
            created_ids,
        ).fetchall()
        return [dict(row) for row in rows]
