from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import CategoryRule, Classification, ParsedMail, ReadStatus


DEFAULT_UNKNOWN = CategoryRule(
    id="unknown_unclassified",
    title="Неразобранные обращения",
    folder="10_unknown_unclassified",
    description="Письма без уверенного совпадения с правилами.",
)

DEFAULT_QUARANTINE = {
    ReadStatus.EMPTY: CategoryRule("quarantine_empty", "Пустые письма", "90_quarantine_empty"),
    ReadStatus.UNSUPPORTED: CategoryRule(
        "quarantine_unsupported", "Неподдерживаемые форматы", "91_quarantine_unsupported"
    ),
    ReadStatus.CORRUPTED: CategoryRule("quarantine_corrupted", "Поврежденные письма", "92_quarantine_corrupted"),
    ReadStatus.DECODE_ERROR: CategoryRule(
        "quarantine_decode_error", "Ошибки чтения текста", "93_quarantine_decode_error"
    ),
}


class RuleBasedClassifier:
    """Scores configured keyword rules and chooses the best category."""

    def __init__(
        self,
        rules: list[CategoryRule],
        *,
        unknown: CategoryRule = DEFAULT_UNKNOWN,
        quarantine: dict[ReadStatus, CategoryRule] | None = None,
        min_score: int = 2,
    ) -> None:
        self.rules = rules
        self.unknown = unknown
        self.quarantine = quarantine or DEFAULT_QUARANTINE
        self.min_score = min_score

    @classmethod
    def from_config(cls, path: Path) -> "RuleBasedClassifier":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        unknown = _rule_from_mapping(data.get("unknown", {}), fallback=DEFAULT_UNKNOWN)
        quarantine = dict(DEFAULT_QUARANTINE)
        for key, value in data.get("quarantine", {}).items():
            status = ReadStatus(key)
            quarantine[status] = _rule_from_mapping(value, fallback=quarantine[status])
        rules = [_rule_from_mapping(item) for item in data.get("categories", [])]
        return cls(rules, unknown=unknown, quarantine=quarantine, min_score=int(data.get("min_score", 2)))

    def classify(self, mail: ParsedMail) -> Classification:
        if mail.status != ReadStatus.OK:
            rule = self.quarantine.get(mail.status, DEFAULT_QUARANTINE[ReadStatus.UNSUPPORTED])
            return Classification(
                category_id=rule.id,
                title=rule.title,
                folder=rule.folder,
                score=0,
                reason=mail.reason or mail.status.value,
            )

        text = " ".join([mail.subject, mail.sender, mail.text]).casefold()
        candidates: list[tuple[int, int, CategoryRule, tuple[str, ...]]] = []
        for rule in self.rules:
            score, matched = self._score_rule(rule, text)
            if score >= self.min_score:
                candidates.append((score, rule.priority, rule, tuple(matched)))

        if not candidates:
            return Classification(
                category_id=self.unknown.id,
                title=self.unknown.title,
                folder=self.unknown.folder,
                score=0,
                reason="no category reached the confidence threshold",
            )

        score, _priority, rule, matched = max(candidates, key=lambda item: (item[0], item[1]))
        return Classification(
            category_id=rule.id,
            title=rule.title,
            folder=rule.folder,
            score=score,
            matched_terms=matched[:12],
            reason=f"matched {len(matched)} rule terms",
        )

    def _score_rule(self, rule: CategoryRule, text: str) -> tuple[int, list[str]]:
        score = 0
        matched: list[str] = []
        for keyword in rule.strong_keywords:
            if keyword.casefold() in text:
                score += 3
                matched.append(keyword)
        for keyword in rule.keywords:
            if keyword.casefold() in text:
                score += 1
                matched.append(keyword)
        for pattern in rule.regex:
            if re.search(pattern, text, flags=re.IGNORECASE):
                score += 2
                matched.append(f"regex:{pattern}")
        return score, matched


def _rule_from_mapping(data: dict[str, Any], fallback: CategoryRule | None = None) -> CategoryRule:
    base = fallback or CategoryRule(id="", title="", folder="")
    return CategoryRule(
        id=str(data.get("id", base.id)),
        title=str(data.get("title", base.title)),
        folder=str(data.get("folder", base.folder)),
        priority=int(data.get("priority", base.priority)),
        description=str(data.get("description", base.description)),
        strong_keywords=tuple(str(item) for item in data.get("strong_keywords", base.strong_keywords)),
        keywords=tuple(str(item) for item in data.get("keywords", base.keywords)),
        regex=tuple(str(item) for item in data.get("regex", base.regex)),
    )
