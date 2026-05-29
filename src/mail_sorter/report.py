from __future__ import annotations

import csv
import html
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from .models import ProcessResult


class ReportWriter:
    def write_all(self, results: list[ProcessResult], outbox_dir: Path) -> dict[str, Path]:
        report_dir = Path(outbox_dir) / "_reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        paths = {
            "csv": report_dir / "classification.csv",
            "json": report_dir / "summary.json",
            "markdown": report_dir / "summary.md",
            "html": report_dir / "summary.html",
        }
        summary = self._summary(results)
        self._write_csv(results, paths["csv"])
        paths["json"].write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        paths["markdown"].write_text(self._markdown(summary, results), encoding="utf-8")
        paths["html"].write_text(self._html(summary, results), encoding="utf-8")
        return paths

    def _summary(self, results: list[ProcessResult]) -> dict[str, object]:
        by_category = Counter(result.classification.category_id for result in results)
        by_status = Counter(result.mail.status.value for result in results)
        by_action = Counter(result.action for result in results)
        readable = sum(1 for result in results if result.mail.readable)
        quarantine = sum(1 for result in results if result.classification.category_id.startswith("quarantine_"))
        return {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "total_files": len(results),
            "readable_files": readable,
            "quarantine_files": quarantine,
            "categories": dict(sorted(by_category.items())),
            "statuses": dict(sorted(by_status.items())),
            "actions": dict(sorted(by_action.items())),
        }

    def _write_csv(self, results: list[ProcessResult], path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "filename",
                    "category_id",
                    "category_title",
                    "score",
                    "status",
                    "reason",
                    "matched_terms",
                    "sender",
                    "subject",
                    "destination",
                ],
            )
            writer.writeheader()
            for result in results:
                writer.writerow(
                    {
                        "filename": result.source_path.name,
                        "category_id": result.classification.category_id,
                        "category_title": result.classification.title,
                        "score": result.classification.score,
                        "status": result.mail.status.value,
                        "reason": result.classification.reason or result.mail.reason,
                        "matched_terms": "; ".join(result.classification.matched_terms),
                        "sender": result.mail.sender,
                        "subject": result.mail.subject,
                        "destination": str(result.destination_path or ""),
                    }
                )

    def _markdown(self, summary: dict[str, object], results: list[ProcessResult]) -> str:
        category_lines = self._counter_lines(summary["categories"])
        status_lines = self._counter_lines(summary["statuses"])
        samples = "\n".join(
            f"| {result.source_path.name} | {result.classification.category_id} | {result.mail.status.value} | "
            f"{result.mail.subject[:70]} |"
            for result in results[:15]
        )
        return f"""# Отчет по сортировке почты

Сформировано: {summary["created_at"]}

Всего файлов: **{summary["total_files"]}**  
Прочитано как письма: **{summary["readable_files"]}**  
В карантине: **{summary["quarantine_files"]}**

## Категории

{category_lines}

## Статусы чтения

{status_lines}

## Первые обработанные письма

| Файл | Категория | Статус | Тема |
|---|---|---|---|
{samples}

## Что смотреть вручную

Папки `10_unknown_unclassified` и `9*_quarantine_*` являются очередью ручной проверки. Если в них появляются повторяющиеся типы писем, достаточно добавить новые ключевые слова в `config/categories.json` без изменения кода.
"""

    def _counter_lines(self, value: object) -> str:
        counter = value if isinstance(value, dict) else {}
        if not counter:
            return "- нет данных"
        return "\n".join(f"- `{key}`: {amount}" for key, amount in counter.items())

    def _html(self, summary: dict[str, object], results: list[ProcessResult]) -> str:
        categories = summary["categories"] if isinstance(summary["categories"], dict) else {}
        total = max(int(summary["total_files"] or 1), 1)
        bars = "\n".join(
            f"""
            <tr>
              <td>{html.escape(str(category))}</td>
              <td>{count}</td>
              <td><div class="bar"><span style="width:{(count / total) * 100:.1f}%"></span></div></td>
            </tr>
            """
            for category, count in categories.items()
        )
        rows = "\n".join(
            f"""
            <tr>
              <td>{html.escape(result.source_path.name)}</td>
              <td>{html.escape(result.classification.category_id)}</td>
              <td>{html.escape(result.mail.status.value)}</td>
              <td>{html.escape(result.mail.subject)}</td>
              <td>{html.escape('; '.join(result.classification.matched_terms))}</td>
            </tr>
            """
            for result in results
        )
        return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Отчет по сортировке почты</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 32px; color: #1f2933; }}
    h1, h2 {{ margin-bottom: 8px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 16px 0 32px; }}
    th, td {{ border-bottom: 1px solid #d9e2ec; padding: 8px; text-align: left; vertical-align: top; }}
    th {{ background: #f0f4f8; }}
    .metrics {{ display: flex; gap: 12px; flex-wrap: wrap; margin: 16px 0 24px; }}
    .metric {{ border: 1px solid #d9e2ec; border-radius: 8px; padding: 12px 16px; min-width: 160px; }}
    .metric strong {{ display: block; font-size: 24px; }}
    .bar {{ height: 10px; background: #edf2f7; border-radius: 999px; overflow: hidden; }}
    .bar span {{ display: block; height: 100%; background: #2f80ed; }}
  </style>
</head>
<body>
  <h1>Отчет по сортировке почты</h1>
  <p>Сформировано: {html.escape(str(summary["created_at"]))}</p>
  <div class="metrics">
    <div class="metric"><span>Всего файлов</span><strong>{summary["total_files"]}</strong></div>
    <div class="metric"><span>Прочитано</span><strong>{summary["readable_files"]}</strong></div>
    <div class="metric"><span>Карантин</span><strong>{summary["quarantine_files"]}</strong></div>
  </div>
  <h2>Распределение по категориям</h2>
  <table>
    <thead><tr><th>Категория</th><th>Файлов</th><th>Доля</th></tr></thead>
    <tbody>{bars}</tbody>
  </table>
  <h2>Детализация</h2>
  <table>
    <thead><tr><th>Файл</th><th>Категория</th><th>Статус</th><th>Тема</th><th>Совпадения</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</body>
</html>
"""
