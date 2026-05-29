from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ReadStatus(str, Enum):
    OK = "ok"
    EMPTY = "empty"
    UNSUPPORTED = "unsupported_format"
    CORRUPTED = "corrupted"
    DECODE_ERROR = "decode_error"


@dataclass(frozen=True)
class ParsedMail:
    path: Path
    filename: str
    text: str
    subject: str = ""
    sender: str = ""
    recipient: str = ""
    date: str = ""
    status: ReadStatus = ReadStatus.OK
    reason: str = ""
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def readable(self) -> bool:
        return self.status == ReadStatus.OK


@dataclass(frozen=True)
class CategoryRule:
    id: str
    title: str
    folder: str
    priority: int = 0
    description: str = ""
    strong_keywords: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    regex: tuple[str, ...] = ()


@dataclass(frozen=True)
class Classification:
    category_id: str
    title: str
    folder: str
    score: int
    matched_terms: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class ProcessResult:
    source_path: Path
    destination_path: Path | None
    mail: ParsedMail
    classification: Classification
    action: str
