import uuid
from dataclasses import dataclass, field


@dataclass
class Theme:
    theme_id: uuid.UUID = field(default_factory=uuid.uuid4, kw_only=True)
    title: str
    filename: str
