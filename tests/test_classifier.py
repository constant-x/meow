from __future__ import annotations

import unittest
from pathlib import Path

from mail_sorter.classifier import RuleBasedClassifier
from mail_sorter.models import ParsedMail, ReadStatus


CONFIG = Path(__file__).resolve().parents[1] / "config" / "categories.json"


class RuleBasedClassifierTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.classifier = RuleBasedClassifier.from_config(CONFIG)

    def classify_text(self, text: str, subject: str = "") -> str:
        mail = ParsedMail(path=Path("mail.txt"), filename="mail.txt", text=text, subject=subject)
        return self.classifier.classify(mail).category_id

    def test_main_business_categories(self) -> None:
        cases = [
            ("У нас критичный инцидент: система возвращает ошибку 500. Работа остановлена.", "critical_incidents"),
            ("Прошу выдать доступ сотруднику к GitLab. Уровень доступа согласован.", "access_requests"),
            ("Прошу принять заявку на ремонт. Устройство: ноутбук. Сломался экран.", "hardware_requests"),
            ("Не могу установить Zoom, установщик зависает после обновления.", "software_support"),
            ("Направляем счёт и акт выполненных работ. Передать в бухгалтерию.", "finance_documents"),
            ("Прошу согласовать ежегодный отпуск на 14 дней.", "hr_admin"),
            ("Внешний партнёр сообщает об ошибке при подключении к нашему API: 401 Unauthorized.", "external_clients"),
            ("Автоматическое уведомление. Сервис: API Gateway. Метрика: CPU usage 77%.", "monitoring_notifications"),
            ("Корпоративный дайджест: итоги квартала и полная версия новости.", "info_news"),
        ]
        for text, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(self.classify_text(text), expected)

    def test_spam_has_priority_over_access_words(self) -> None:
        text = "Ваш аккаунт будет заблокирован. Немедленно введите логин и пароль по ссылке."

        self.assertEqual(self.classify_text(text), "spam_phishing")

    def test_urgent_hr_message_is_not_critical_incident(self) -> None:
        text = "Прошу согласовать ежегодный отпуск с 9.7.2025 на 14 дней."

        self.assertEqual(self.classify_text(text, subject="URGENT: Больничный лист"), "hr_admin")

    def test_unclear_message_falls_back_to_unknown(self) -> None:
        text = "Коллеги, привет! ??? Это уже второй запрос по данной теме."

        self.assertEqual(self.classify_text(text, subject="Проблема"), "unknown_unclassified")

    def test_non_readable_mail_goes_to_quarantine(self) -> None:
        mail = ParsedMail(
            path=Path("image.jpeg"),
            filename="image.jpeg",
            text="",
            status=ReadStatus.UNSUPPORTED,
            reason="unsupported suffix: .jpeg",
        )

        result = self.classifier.classify(mail)

        self.assertEqual(result.category_id, "quarantine_unsupported")


if __name__ == "__main__":
    unittest.main()
