"""Bentuk kiriman dan jawaban kategori pengeluaran."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.text_policy import tidy

NAME_MAX = 60


class CategoryWrite(BaseModel):
    """Dipakai untuk membuat dan mengubah; satu-satunya isian kategori adalah namanya."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=NAME_MAX * 2)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        cleaned = tidy(value)
        if not 1 <= len(cleaned) <= NAME_MAX:
            raise ValueError("name")
        return cleaned


class CategoryOut(BaseModel):
    id: str
    name: str
    archived: bool
    etag: str


class CategoryPage(BaseModel):
    categories: list[CategoryOut]
    next_page_token: str
