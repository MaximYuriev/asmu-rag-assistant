import uuid
from typing import Self

from pydantic import BaseModel

from src.core.assistant.entities.theme import Theme


class ThemeResponseSchema(BaseModel):
    theme_id: uuid.UUID
    title: str
    filename: str

    @classmethod
    def from_entity(cls, theme: Theme) -> Self:
        return cls(
            theme_id=theme.theme_id,
            title=theme.title,
            filename=theme.filename,
        )


class ThemeShortResponse(BaseModel):
    theme_id: uuid.UUID
    title: str

    @classmethod
    def from_entity(cls, theme: Theme) -> Self:
        return cls(
            theme_id=theme.theme_id,
            title=theme.title,
        )
