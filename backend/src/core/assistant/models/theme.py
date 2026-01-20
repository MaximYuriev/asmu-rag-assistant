import uuid
from typing import Self

from sqlalchemy.orm import Mapped, mapped_column

from src.core.assistant.entities.theme import Theme
from src.core.commons.model import SQLBaseModel


class ThemeSQLModel(SQLBaseModel):
    __tablename__ = "theme"

    theme_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    title: Mapped[str]
    filename: Mapped[str]

    @classmethod
    def from_entity(cls, theme: Theme) -> Self:
        return cls(
            theme_id=theme.theme_id,
            title=theme.title,
            filename=theme.filename,
        )

    def to_entity(self) -> Theme:
        return Theme(
            theme_id=self.theme_id,
            title=self.title,
            filename=self.filename,
        )
