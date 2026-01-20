import uuid

from src.core.assistant.dto.exam import CreateExamDTO
from src.core.assistant.entities.exam import Exam
from src.core.assistant.exceptions.exam import UserAlreadyTakingExamException, ExamQuestionCountException
from src.core.assistant.exceptions.exam_theme import ExamThemeNotFoundException
from src.core.assistant.interfaces.repositories.exam import ExamRepository
from src.core.assistant.interfaces.repositories.exam_theme import ExamThemeRepository


class BaseExamUseCase:
    def __init__(self, exam_repository: ExamRepository):
        self._exam_repository = exam_repository


class CreateExamUseCase(BaseExamUseCase):
    def __init__(
            self,
            exam_repository: ExamRepository,
            exam_theme_repository: ExamThemeRepository,
    ):
        super().__init__(exam_repository)
        self._exam_theme_repository = exam_theme_repository

    async def __call__(self, create_exam_dto: CreateExamDTO) -> Exam:
        if await self._exam_repository.check_user_exam_in_work(create_exam_dto.user_id):
            raise UserAlreadyTakingExamException(create_exam_dto.user_id)

        if not (0 < create_exam_dto.question_count <= 5):
            raise ExamQuestionCountException(create_exam_dto.question_count)

        try:
            exam_theme = await self._exam_theme_repository.get_exam_theme_by_id(create_exam_dto.exam_theme_id)
        except ExamThemeNotFoundException:
            exam_theme = await self._exam_theme_repository.get_exam_theme_by_theme_id(create_exam_dto.exam_theme_id)

        exam = Exam(
            create_exam_dto.user_id,
            create_exam_dto.question_count,
            theme=exam_theme,
        )

        await self._exam_repository.add_exam(exam)

        return exam


class GetExamUseCase(BaseExamUseCase):
    async def __call__(self, exam_id: uuid.UUID) -> Exam:
        return await self._exam_repository.get_exam_by_id(exam_id)


class GetUsersExamUseCase(BaseExamUseCase):
    async def __call__(self, user_id: int) -> list[Exam]:
        return await self._exam_repository.get_user_exam_list(user_id)


class GetUserInWorkExamUseCase(BaseExamUseCase):
    async def __call__(self, user_id: int) -> Exam:
        return await self._exam_repository.get_user_in_work_exam(user_id)
