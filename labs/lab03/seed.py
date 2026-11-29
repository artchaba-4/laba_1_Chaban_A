"""Початкове заповнення SQLite-бази навчальними даними з JSON."""

import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from labs.lab03.config import ALLOWED_STATUSES
from labs.lab03.database import BASE_DIR, get_connection, initialize_database

SEED_PATH = BASE_DIR / "data" / "seed.json"

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def validate_seed_data(data: dict) -> tuple[list[dict], list[dict]]:
    """Перевірити структуру та значення початкового набору даних."""
    if not isinstance(data, dict):
        raise TypeError("Кореневий елемент seed.json має бути об'єктом.")

    categories = data.get("categories")
    records = data.get("records")

    if not isinstance(categories, list) or len(categories) != 3:
        raise ValueError("Поле 'categories' має містити рівно 3 категорії.")
    if not isinstance(records, list) or len(records) != 8:
        raise ValueError("Поле 'records' має містити рівно 8 записів.")

    for cat in categories:
        if not isinstance(cat.get("id"), int) or cat["id"] <= 0:
            raise ValueError(f"Некоректний id категорії: {cat}")
        name = cat.get("name")
        if not isinstance(name, str) or not (2 <= len(name.strip()) <= 40):
            raise ValueError(f"Некоректна назва категорії: {cat}")

    for rec in records:
        code = rec.get("code")
        title = rec.get("title")
        cat_id = rec.get("category_id")
        val = rec.get("value")
        status = rec.get("status")

        if not isinstance(code, str) or not (3 <= len(code.strip()) <= 40):
            raise ValueError(f"Некоректний code запису: {rec}")
        if not isinstance(title, str) or not (3 <= len(title.strip()) <= 120):
            raise ValueError(f"Некоректний title запису: {rec}")
        if not isinstance(cat_id, int) or cat_id <= 0:
            raise ValueError(f"Некоректний category_id запису: {rec}")
        if not isinstance(val, (int, float)) or isinstance(val, bool) or val < 0:
            raise ValueError(f"Некоректне value запису: {rec}")
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Некоректний status запису: {rec}")

    return categories, records


def seed_database(seed_file: Path = SEED_PATH) -> None:
    """Заповнити базу даних початковими даними в межах однієї транзакції."""
    initialize_database()

    if not seed_file.exists():
        logger.error("Файл початкових даних не знайдено: %s", seed_file)
        return

    try:
        raw_data = json.loads(seed_file.read_text(encoding="utf-8"))
        categories, records = validate_seed_data(raw_data)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        logger.error("Помилка валідації початкових даних: %s", exc)
        return

    with closing(get_connection()) as connection:
        cat_count = connection.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        rec_count = connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]

        if cat_count > 0 or rec_count > 0:
            logger.info(
                "База даних уже містить дані (категорій: %d, записів: %d). "
                "Повторне заповнення скасовано без змін.",
                cat_count,
                rec_count,
            )
            return

        try:
            with connection:
                connection.executemany(
                    "INSERT INTO categories (id, name) VALUES (?, ?)",
                    [(c["id"], c["name"].strip()) for c in categories],
                )
                connection.executemany(
                    """
                    INSERT INTO records (code, title, category_id, value, status)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            r["code"].strip(),
                            r["title"].strip(),
                            r["category_id"],
                            float(r["value"]),
                            r["status"],
                        )
                        for r in records
                    ],
                )
            logger.info(
                "Базу даних успішно заповнено: додано %d категорій та %d записів.",
                len(categories),
                len(records),
            )
        except sqlite3.Error as exc:
            logger.error(
                "Помилка SQLite під час заповнення бази. Зміни скасовано: %s", exc
            )


if __name__ == "__main__":
    seed_database()
