import uuid
from datetime import datetime

from src.core.assistant.dto.answer import CreateAnswerDTO
from src.core.assistant.entities.answer import Answer
from src.core.assistant.entities.exam import ExamStatus
from src.core.assistant.entities.exam_question import ExamQuestionStatus
from src.core.assistant.interfaces.repositories.answer import AnswerRepository
from src.core.assistant.interfaces.repositories.exam import ExamRepository
from src.core.assistant.interfaces.uow.answer import AnswerUnitOfWork
from src.core.rag import is_substantive_answer, GigaChatLiteLLM, answer_question


class CreateAnswerUseCase:
    def __init__(
            self,
            uow: AnswerUnitOfWork,
            llm_model: GigaChatLiteLLM
    ):
        self._uow = uow
        self._llm_model = llm_model

    async def __call__(self, create_answer_dto: CreateAnswerDTO) -> Answer:
        async with self._uow:
            exam = await self._uow.exam_repository.get_user_in_work_exam(create_answer_dto.user_id)

            exam_question = await self._uow.exam_question_repository.get_unanswered_exam_question(exam.exam_id)
            exam_question.status = ExamQuestionStatus.ANSWERED
            await self._uow.exam_question_repository.update_exam_question(exam_question)

            current_answered_question_count = await self._uow.exam_question_repository.get_answered_exam_question_count(
                exam.exam_id
            )
            if exam.question_count - current_answered_question_count == 0:
                exam.status = ExamStatus.COMPLETED
                exam.end_exam = datetime.now()
                await self._uow.exam_repository.update_exam(exam)

            is_correct_answer = answer_question(
                question=exam_question.question.text,
                answer=create_answer_dto.answer_text,
                model=self._llm_model,
            )

            print(is_correct_answer)

            answer = Answer(
                exam_question=exam_question,
                answer_text=create_answer_dto.answer_text,
                is_correct=is_correct_answer if is_correct_answer else False,
            )

            await self._uow.answer_repository.add_answer(answer)

            await self._uow.commit()

            return answer


class GetUserAnswerListByExamIdUseCase:
    def __init__(
            self,
            exam_repository: ExamRepository,
            answer_repository: AnswerRepository,
    ):
        self._exam_repository = exam_repository
        self._answer_repository = answer_repository

    async def __call__(self, exam_id: uuid.UUID) -> list[Answer]:
        exam = await self._exam_repository.get_exam_by_id(exam_id)

        return await self._answer_repository.get_answer_list_by_exam_id(exam.exam_id)


class GetAllUsersAnswerUseCase:
    def __init__(
            self,
            answer_repository: AnswerRepository,
    ):
        self._answer_repository = answer_repository

    async def __call__(self, user_id: int) -> list[Answer]:
        return await self._answer_repository.get_answer_list_by_user_id(user_id)
