from src.core.assistant.interfaces.repositories.exam_theme import ExamThemeRepository
from src.core.assistant.interfaces.repositories.theme import ThemeRepository
from src.core.assistant.interfaces.uow.theme import ThemeUnitOfWork
from src.core.assistant.repositories.exam_theme import SQLAlchemyExamThemeRepository
from src.core.assistant.repositories.theme import SQLAlchemyThemeRepository
from src.core.commons.uow.sql import SQLAlchemyUnitOfWork


class SQLAlchemyThemeUnitOfWork(ThemeUnitOfWork, SQLAlchemyUnitOfWork):
    async def __aenter__(self):
        await super().__aenter__()
        self._theme_repository = SQLAlchemyThemeRepository(self._session)
        self._exam_theme_repository = SQLAlchemyExamThemeRepository(self._session)

    @property
    def theme_repository(self) -> ThemeRepository:
        return self._theme_repository

    @property
    def exam_theme_repository(self) -> ExamThemeRepository:
        return self._exam_theme_repository
