"""Pydantic-моделі запитів і відповідей для Web API."""

from pydantic import BaseModel, ConfigDict, Field

from labs.lab03.config import MIN_VALUE, AllowedStatus


class StrictModel(BaseModel):
    """Базова модель із забороною зайвих полів та обрізанням пробілів."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )


class CategoryCreate(StrictModel):
    """Модель створення категорії."""

    name: str = Field(
        min_length=2, max_length=40, description="Назва джерела повідомлень"
    )


class CategoryRead(BaseModel):
    """Модель відповіді для категорії."""

    id: int
    name: str


class RecordCreate(StrictModel):
    """Модель створення запису вимірювання."""

    code: str = Field(min_length=3, max_length=40, description="Унікальний код запису")
    title: str = Field(min_length=3, max_length=120, description="Назва вимірювання")
    category_id: int = Field(gt=0, description="Ідентифікатор категорії")
    value: float = Field(
        ge=MIN_VALUE,
        allow_inf_nan=False,
        description="Тривалість опрацювання у хвилинах (>= 0)",
    )
    status: AllowedStatus = Field(description="Стан перевірки вимірювання")


class RecordReplace(RecordCreate):
    """Модель повної заміни змінюваних полів запису (PUT)."""


class RecordRead(BaseModel):
    """Модель відповіді для запису з назвою категорії."""

    id: int
    code: str
    title: str
    category_id: int
    category_name: str
    value: float
    status: AllowedStatus


class PingResponse(BaseModel):
    """Модель відповіді перевірки доступності сервісу."""

    status: str


class StudentResponse(BaseModel):
    """Модель відповіді з інформацією про студента."""

    student_name: str
    group_name: str
    variant_number: int
