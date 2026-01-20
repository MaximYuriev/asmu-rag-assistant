import uuid

from src.core.assistant.dto.exam_question import AskExamQuestionDTO
from src.core.assistant.entities.exam_question import ExamQuestion
from src.core.assistant.exceptions.exam import ExamNotFoundException, ExamWithoutQuestionException
from src.core.assistant.exceptions.exam_question import UserHaveUnansweredQuestionException
from src.core.assistant.interfaces.repositories.exam import ExamRepository
from src.core.assistant.interfaces.repositories.exam_question import ExamQuestionRepository
from src.core.assistant.interfaces.repositories.question import QuestionRepository
from src.core.assistant.interfaces.repositories.theme import ThemeRepository


class BaseExamQuestionUseCase:
    def __init__(self, exam_question_repository: ExamQuestionRepository):
        self._exam_question_repository = exam_question_repository


class AskExamQuestionUseCase(BaseExamQuestionUseCase):
    def __init__(
            self,
            exam_question_repository: ExamQuestionRepository,
            question_repository: QuestionRepository,
            exam_repository: ExamRepository,
            theme_repository: ThemeRepository,
    ):
        self._question_repository = question_repository
        self._exam_repository = exam_repository
        self._theme_repository = theme_repository
        super().__init__(exam_question_repository)

    async def __call__(self, ask_exam_question_dto: AskExamQuestionDTO) -> ExamQuestion:
        exam = await self._exam_repository.get_user_in_work_exam(ask_exam_question_dto.user_id)
        theme = await self._theme_repository.get_theme_by_title(exam.theme.title)

        if not (await self._exam_question_repository.check_all_exam_question_answered(exam.exam_id)):
            raise UserHaveUnansweredQuestionException(exam_id=exam.exam_id)

        exam_question_list = await self._exam_question_repository.get_exam_question_list(exam.exam_id)
        question_list = [exam_question.question for exam_question in exam_question_list]

        if theme is None:
            question = await self._question_repository.get_random_question(exclude=question_list)
        else:
            question = await self._question_repository.get_random_question_for_theme(theme=theme, exclude=question_list)

        exam_question = ExamQuestion(
            exam_id=exam.exam_id,
            question=question,
        )

        await self._exam_question_repository.add_exam_question(exam_question)

        return exam_question


class GetExamQuestionListUseCase(BaseExamQuestionUseCase):
    def __init__(
            self,
            exam_question_repository: ExamQuestionRepository,
            exam_repository: ExamRepository
    ):
        self._exam_repository = exam_repository
        super().__init__(exam_question_repository)

    async def __call__(self, exam_id: uuid.UUID) -> list[ExamQuestion]:
        if not await self._exam_repository.check_exam_exists(exam_id):
            raise ExamNotFoundException(exam_id=exam_id)

        exam_question_list = await self._exam_question_repository.get_exam_question_list(exam_id)

        if not exam_question_list:
            raise ExamWithoutQuestionException(exam_id)

        return exam_question_list


class GetUserExamQuestionListUseCase(BaseExamQuestionUseCase):
    def __init__(
            self,
            exam_question_repository: ExamQuestionRepository,
            exam_repository: ExamRepository
    ):
        self._exam_repository = exam_repository
        super().__init__(exam_question_repository)

    async def __call__(self, user_id: int) -> list[ExamQuestion]:
        exam = await self._exam_repository.get_user_in_work_exam(user_id)

        return await self._exam_question_repository.get_exam_question_list(exam.exam_id)


class GetUnansweredUserExamQuestion(BaseExamQuestionUseCase):
    def __init__(
            self,
            exam_question_repository: ExamQuestionRepository,
            exam_repository: ExamRepository
    ):
        self._exam_repository = exam_repository
        super().__init__(exam_question_repository)

    async def __call__(self, user_id: int) -> ExamQuestion:
        exam = await self._exam_repository.get_user_in_work_exam(user_id)

        return await self._exam_question_repository.get_unanswered_exam_question(exam.exam_id)
