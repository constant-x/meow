from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import ParsedMail, ReadStatus


TEXT_SUFFIXES = {".txt", ""}
JSON_SUFFIXES = {".json"}

HEADER_ALIASES = {
    "from": "sender",
    "от кого": "sender",
    "ot kogo": "sender",
    "to": "recipient",
    "кому": "recipient",
    "komu": "recipient",
    "date": "date",
    "дата": "date",
    "data": "date",
    "subject": "subject",
    "тема": "subject",
    "tema": "subject",
}

HEADER_RE = re.compile(r"^\s*([A-Za-zА-Яа-яЁё ]+)\s*:\s*(.*)\s*$")


class MailReader:
    """Reads plain-text and JSON-like email files into a normalized model."""

    def read(self, path: Path) -> ParsedMail:
        path = Path(path)
        if not path.is_file():
            return self._problem(path, ReadStatus.UNSUPPORTED, "not a regular file")
        if path.name.startswith("."):
            return self._problem(path, ReadStatus.UNSUPPORTED, "hidden system file")

        suffix = path.suffix.lower()
        if suffix in TEXT_SUFFIXES:
            return self._read_text_mail(path)
        if suffix in JSON_SUFFIXES:
            return self._read_json_mail(path)
        return self._problem(path, ReadStatus.UNSUPPORTED, f"unsupported suffix: {suffix or '<none>'}")

    def _read_text_mail(self, path: Path) -> ParsedMail:
        decoded = self._decode(path)
        if decoded.status != ReadStatus.OK:
            return decoded
        text = decoded.text
        if not text.strip():
            return self._problem(path, ReadStatus.EMPTY, "file is empty")
        headers = self._extract_headers(text)
        return ParsedMail(
            path=path,
            filename=path.name,
            text=text,
            subject=headers.get("subject", ""),
            sender=headers.get("sender", ""),
            recipient=headers.get("recipient", ""),
            date=headers.get("date", ""),
            metadata=headers,
        )

    def _read_json_mail(self, path: Path) -> ParsedMail:
        decoded = self._decode(path)
        if decoded.status != ReadStatus.OK:
            return decoded
        if not decoded.text.strip():
            return self._problem(path, ReadStatus.EMPTY, "JSON file is empty")

        try:
            data = json.loads(decoded.text)
        except json.JSONDecodeError as exc:
            return self._problem(path, ReadStatus.CORRUPTED, f"invalid JSON: {exc.msg}")

        if not isinstance(data, dict):
            return self._problem(path, ReadStatus.CORRUPTED, "JSON root is not an object")

        sender = self._string_field(data, "from", "sender")
        recipient = self._string_field(data, "to", "recipient")
        subject = self._string_field(data, "subject", "тема")
        body = self._string_field(data, "body", "text", "message")
        date = self._string_field(data, "date")
        text = "\n".join(
            part
            for part in [
                f"From: {sender}" if sender else "",
                f"To: {recipient}" if recipient else "",
                f"Date: {date}" if date else "",
                f"Subject: {subject}" if subject else "",
                "",
                body,
            ]
            if part
        )
        if not text.strip():
            return self._problem(path, ReadStatus.EMPTY, "JSON has no readable mail fields")
        return ParsedMail(
            path=path,
            filename=path.name,
            text=text,
            subject=subject,
            sender=sender,
            recipient=recipient,
            date=date,
            metadata={"sender": sender, "recipient": recipient, "subject": subject, "date": date},
        )

    def _decode(self, path: Path) -> ParsedMail:
        try:
            payload = path.read_bytes()
        except OSError as exc:
            return self._problem(path, ReadStatus.DECODE_ERROR, f"cannot read file: {exc}")

        if not payload:
            return self._problem(path, ReadStatus.EMPTY, "file is empty")

        for encoding in ("utf-8", "utf-8-sig", "cp1251"):
            try:
                return ParsedMail(path=path, filename=path.name, text=payload.decode(encoding))
            except UnicodeDecodeError:
                continue
        return self._problem(path, ReadStatus.DECODE_ERROR, "cannot decode as utf-8, utf-8-sig or cp1251")

    def _extract_headers(self, text: str) -> dict[str, str]:
        headers: dict[str, str] = {}
        for line in text.splitlines()[:30]:
            match = HEADER_RE.match(line)
            if not match:
                continue
            raw_name, value = match.groups()
            key = HEADER_ALIASES.get(raw_name.strip().casefold())
            if not key:
                continue
            cleaned = value.strip()
            if cleaned and not headers.get(key):
                headers[key] = cleaned
            elif key == "subject" and not headers.get(key) and cleaned:
                headers[key] = cleaned
        return headers

    def _problem(self, path: Path, status: ReadStatus, reason: str) -> ParsedMail:
        return ParsedMail(path=path, filename=path.name, text="", status=status, reason=reason)

    def _string_field(self, data: dict[str, Any], *names: str) -> str:
        for name in names:
            value = data.get(name)
            if isinstance(value, str):
                return value.strip()
        return ""
