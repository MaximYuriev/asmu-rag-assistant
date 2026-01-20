import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.assistant.entities.theme import Theme
from src.core.assistant.exceptions.theme import ThemeNotFoundException
from src.core.assistant.interfaces.repositories.theme import ThemeRepository
from src.core.assistant.models.theme import ThemeSQLModel


class SQLAlchemyThemeRepository(ThemeRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def add_theme(self, theme: Theme) -> None:
        model = ThemeSQLModel.from_entity(theme)
        self._session.add(model)

    async def get_theme_by_id(self, theme_id: uuid.UUID) -> Theme:
        query = select(ThemeSQLModel).where(ThemeSQLModel.theme_id == theme_id)

        model = await self._session.scalar(query)
        if model is None:
            raise ThemeNotFoundException(theme_id)

        return model.to_entity()

    async def get_theme_list(self) -> list[Theme]:
        query = select(ThemeSQLModel)

        model_list = await self._session.scalars(query)

        return [model.to_entity() for model in model_list]

    async def title_is_unique(self, title: str) -> bool:
        query = select(ThemeSQLModel).where(ThemeSQLModel.title == title)

        model = await self._session.scalar(query)

        return not bool(model)

    async def get_theme_by_title(self, title: str) -> Theme | None:
        query = select(ThemeSQLModel).where(ThemeSQLModel.title == title)

        model = await self._session.scalar(query)

        if model is None:
            return None

        return model.to_entity()
