from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .classifier import RuleBasedClassifier
from .processor import MailProcessor
from .reader import MailReader
from .report import ReportWriter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sort corporate support emails into semantic folders.")
    parser.add_argument("--inbox", type=Path, default=Path("inbox"), help="Directory with incoming mail files.")
    parser.add_argument("--outbox", type=Path, default=Path("sorted_mail"), help="Directory for sorted folders.")
    parser.add_argument("--config", type=Path, default=Path("config/categories.json"), help="Category rule config.")
    parser.add_argument(
        "--mode",
        choices=("move", "copy", "dry-run"),
        default="move",
        help="Move files, copy files, or only build a report without touching files.",
    )
    parser.add_argument("--verbose", action="store_true", help="Print detailed processing logs.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        logger = _configure_logging(args.outbox, args.verbose)
        classifier = RuleBasedClassifier.from_config(args.config)
        processor = MailProcessor(MailReader(), classifier, logger=logger)
        results = processor.process(args.inbox, args.outbox, mode=args.mode)
        report_paths = ReportWriter().write_all(results, args.outbox)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Processed files: {len(results)}")
    print(f"Mode: {args.mode}")
    print("Reports:")
    for name, path in report_paths.items():
        print(f"  {name}: {path}")
    print("Category summary:")
    for category_id, count in sorted(_category_counts(results).items()):
        print(f"  {category_id}: {count}")
    return 0


def _configure_logging(outbox: Path, verbose: bool) -> logging.Logger:
    log_dir = Path(outbox) / "_reports"
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("mail_sorter")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(log_dir / "processing.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if verbose:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
    return logger


def _category_counts(results):
    counts: dict[str, int] = {}
    for result in results:
        counts[result.classification.category_id] = counts.get(result.classification.category_id, 0) + 1
    return counts


if __name__ == "__main__":
    raise SystemExit(main())
