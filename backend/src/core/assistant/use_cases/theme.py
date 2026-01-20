import uuid

from unidecode import unidecode

from src.core.assistant.dto.theme import CreateThemeDTO
from src.core.assistant.entities.exam import ExamTheme
from src.core.assistant.entities.theme import Theme
from src.core.assistant.exceptions.theme import ThemeTitleNotUniqueException
from src.core.assistant.interfaces.repositories.theme import ThemeRepository
from src.core.assistant.interfaces.uow.theme import ThemeUnitOfWork
from src.core.commons.interfaces.storages.s3 import S3Storage


class BaseThemeUseCase:
    def __init__(self, theme_repository: ThemeRepository):
        self._theme_repository = theme_repository


class CreateThemeUseCase:
    def __init__(
            self,
            uow: ThemeUnitOfWork,
            s3_storage: S3Storage,
    ):
        self._uow = uow
        self._s3_storage = s3_storage

    async def __call__(self, create_theme_dto: CreateThemeDTO) -> Theme:
        async with self._uow:
            if not await self._uow.theme_repository.title_is_unique(create_theme_dto.title):
                raise ThemeTitleNotUniqueException(title=create_theme_dto.title)

            theme = Theme(
                title=create_theme_dto.title,
                filename=unidecode(create_theme_dto.filename),
            )
            exam_theme = ExamTheme(
                title=create_theme_dto.title,
            )

            await self._uow.theme_repository.add_theme(theme)
            await self._uow.exam_theme_repository.add_exam_theme(exam_theme)

            await self._s3_storage.upload_file(create_theme_dto.file_data.read(), theme.filename)

            await self._uow.commit()

            return theme


class GetThemeByIdUseCase(BaseThemeUseCase):
    async def __call__(self, theme_id: uuid.UUID) -> Theme:
        return await self._theme_repository.get_theme_by_id(theme_id)


class GetThemeListUseCase(BaseThemeUseCase):
    async def __call__(self) -> list[Theme]:
        return await self._theme_repository.get_theme_list()


class GetThemeFileUseCase(BaseThemeUseCase):
    def __init__(
            self,
            theme_repository: ThemeRepository,
            s3_storage: S3Storage,
    ):
        super().__init__(theme_repository)
        self._s3_storage = s3_storage

    async def __call__(self, theme_id: uuid.UUID) -> tuple[Theme, bytes]:
        theme = await self._theme_repository.get_theme_by_id(theme_id)

        theme_file = await self._s3_storage.download_file(theme.filename)

        return theme, theme_file
