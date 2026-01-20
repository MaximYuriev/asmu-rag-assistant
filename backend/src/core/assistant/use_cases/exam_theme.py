import uuid

from src.core.assistant.dto.exam_theme import CreateExamThemeDTO
from src.core.assistant.entities.exam import ExamTheme
from src.core.assistant.interfaces.repositories.exam_theme import ExamThemeRepository


class BaseExamThemeUseCase:
    def __init__(
            self,
            exam_theme_repository: ExamThemeRepository,
    ):
        self._exam_theme_repository = exam_theme_repository


class CreateExamThemeUseCase(BaseExamThemeUseCase):
    async def __call__(self, create_exam_theme_dto: CreateExamThemeDTO) -> ExamTheme:
        exam_theme = ExamTheme(
            title=create_exam_theme_dto.title,
        )

        await self._exam_theme_repository.add_exam_theme(exam_theme, autocommit=True)

        return exam_theme


class GetExamThemeUseCase(BaseExamThemeUseCase):
    async def __call__(self, exam_theme_id: uuid.UUID) -> ExamTheme:
        return await self._exam_theme_repository.get_exam_theme_by_id(exam_theme_id)


class GetExamThemeListUseCase(BaseExamThemeUseCase):
    async def __call__(self) -> list[ExamTheme]:
        return await self._exam_theme_repository.get_exam_theme_list()
