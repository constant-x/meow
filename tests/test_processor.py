from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mail_sorter.classifier import RuleBasedClassifier
from mail_sorter.processor import MailProcessor
from mail_sorter.reader import MailReader
from mail_sorter.report import ReportWriter


CONFIG = Path(__file__).resolve().parents[1] / "config" / "categories.json"


class MailProcessorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.inbox = self.root / "inbox"
        self.outbox = self.root / "sorted"
        self.inbox.mkdir()
        classifier = RuleBasedClassifier.from_config(CONFIG)
        self.processor = MailProcessor(MailReader(), classifier)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_copy_mode_sorts_files_and_preserves_source(self) -> None:
        source = self.inbox / "mail.txt"
        source.write_text("Subject: Запрос доступа к VPN\n\nПрошу выдать доступ к VPN.", encoding="utf-8")

        results = self.processor.process(self.inbox, self.outbox, mode="copy")

        self.assertTrue(source.exists())
        self.assertEqual(results[0].classification.category_id, "access_requests")
        self.assertTrue((self.outbox / "03_access_requests" / "mail.txt").exists())

    def test_move_mode_moves_empty_file_to_quarantine(self) -> None:
        source = self.inbox / "empty.txt"
        source.write_text("", encoding="utf-8")

        results = self.processor.process(self.inbox, self.outbox, mode="move")

        self.assertFalse(source.exists())
        self.assertEqual(results[0].classification.category_id, "quarantine_empty")
        self.assertTrue((self.outbox / "90_quarantine_empty" / "empty.txt").exists())

    def test_report_writer_creates_all_report_files(self) -> None:
        (self.inbox / "mail.txt").write_text("Subject: Вы выиграли iPhone\n\nВведите логин и пароль.", encoding="utf-8")
        results = self.processor.process(self.inbox, self.outbox, mode="copy")

        paths = ReportWriter().write_all(results, self.outbox)

        self.assertEqual(set(paths), {"csv", "json", "markdown", "html"})
        for path in paths.values():
            with self.subTest(path=path):
                self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
