from __future__ import annotations

import logging
import shutil
from pathlib import Path

from .classifier import RuleBasedClassifier
from .models import ProcessResult
from .reader import MailReader


class MailProcessor:
    def __init__(self, reader: MailReader, classifier: RuleBasedClassifier, logger: logging.Logger | None = None) -> None:
        self.reader = reader
        self.classifier = classifier
        self.logger = logger or logging.getLogger(__name__)

    def process(self, inbox_dir: Path, outbox_dir: Path, *, mode: str = "move") -> list[ProcessResult]:
        inbox_dir = Path(inbox_dir)
        outbox_dir = Path(outbox_dir)
        if mode not in {"move", "copy", "dry-run"}:
            raise ValueError("mode must be one of: move, copy, dry-run")
        if not inbox_dir.is_dir():
            raise FileNotFoundError(f"inbox directory does not exist: {inbox_dir}")

        outbox_dir.mkdir(parents=True, exist_ok=True)
        results: list[ProcessResult] = []
        files = sorted(path for path in inbox_dir.iterdir() if path.is_file())

        for path in files:
            mail = self.reader.read(path)
            classification = self.classifier.classify(mail)
            destination_dir = outbox_dir / classification.folder
            destination_path = self._unique_path(destination_dir / path.name)

            if mode == "dry-run":
                action = "planned"
            else:
                destination_dir.mkdir(parents=True, exist_ok=True)
                if mode == "copy":
                    shutil.copy2(path, destination_path)
                    action = "copied"
                else:
                    shutil.move(str(path), str(destination_path))
                    action = "moved"

            result = ProcessResult(
                source_path=path,
                destination_path=destination_path,
                mail=mail,
                classification=classification,
                action=action,
            )
            results.append(result)
            self.logger.info(
                "%s -> %s [%s, score=%s, status=%s]",
                path.name,
                classification.folder,
                action,
                classification.score,
                mail.status.value,
            )
        return results

    def _unique_path(self, path: Path) -> Path:
        if not path.exists():
            return path
        stem = path.stem
        suffix = path.suffix
        parent = path.parent
        index = 1
        while True:
            candidate = parent / f"{stem}_{index}{suffix}"
            if not candidate.exists():
                return candidate
            index += 1
