"""Конфігурація та константи предметної області (Варіант 9 / Студент 24)."""

from typing import Literal

APP_TITLE = "Security Alert Processing Time API"
APP_DESCRIPTION = (
    "Вебзастосунок для обліку тривалості перевірки та опрацювання "
    "повідомлень про події безпеки (Варіант 9)."
)
APP_VERSION = "1.0.0"

VARIANT_TASK_NUMBER = 9
UNIT = "minutes"
THRESHOLD = 15.0
MIN_VALUE = 0.0
MAX_BULK_ITEMS = 100

AllowedStatus = Literal["new", "in_progress", "done"]
ALLOWED_STATUSES: tuple[str, ...] = ("new", "in_progress", "done")
