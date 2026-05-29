from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mail_sorter.models import ReadStatus
from mail_sorter.reader import MailReader


class MailReaderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.reader = MailReader()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, content: bytes | str) -> Path:
        path = self.root / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    def test_reads_russian_headers(self) -> None:
        path = self.write(
            "mail.txt",
            "От кого: Иван <i@example.com>\nКому: support@example.com\nТема: Запрос доступа к VPN\n\nНужны права.",
        )

        mail = self.reader.read(path)

        self.assertEqual(mail.status, ReadStatus.OK)
        self.assertEqual(mail.sender, "Иван <i@example.com>")
        self.assertEqual(mail.subject, "Запрос доступа к VPN")

    def test_reads_transliterated_headers(self) -> None:
        path = self.write(
            "mail.txt",
            "Ot kogo: user@example.com\nTema: Izmenenie grafika raboty\n\nBoleznennyy list.",
        )

        mail = self.reader.read(path)

        self.assertEqual(mail.status, ReadStatus.OK)
        self.assertEqual(mail.subject, "Izmenenie grafika raboty")

    def test_empty_file_goes_to_empty_status(self) -> None:
        path = self.write("empty.txt", "")

        mail = self.reader.read(path)

        self.assertEqual(mail.status, ReadStatus.EMPTY)

    def test_invalid_json_goes_to_corrupted_status(self) -> None:
        path = self.write("mail.json", '{"from": "test", "subject": "broken", "body":')

        mail = self.reader.read(path)

        self.assertEqual(mail.status, ReadStatus.CORRUPTED)
        self.assertIn("invalid JSON", mail.reason)

    def test_unknown_binary_suffix_is_unsupported(self) -> None:
        path = self.write("mail.bin", b"\x00\x01\x02")

        mail = self.reader.read(path)

        self.assertEqual(mail.status, ReadStatus.UNSUPPORTED)


if __name__ == "__main__":
    unittest.main()
