from dataclasses import dataclass
from typing import BinaryIO


@dataclass(frozen=True)
class CreateThemeDTO:
    title: str
    filename: str
    file_data: BinaryIO
