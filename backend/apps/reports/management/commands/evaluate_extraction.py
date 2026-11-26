import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.reports.benchmark import run_benchmark
from apps.reports.services.ingest import ocr_available


class Command(BaseCommand):
    help = "Benchmark extraction + normalisation + flagging on synthetic reports."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--reports", type=int, default=50)
        parser.add_argument("--seed", type=int, default=7)
        parser.add_argument("--mode", choices=["pdf", "image", "both"], default="both")

    def handle(self, *args: Any, **options: Any) -> None:
        modes = ["pdf", "image"] if options["mode"] == "both" else [options["mode"]]
        for mode in modes:
            if mode == "image" and not ocr_available():
                self.stdout.write("image mode skipped: tesseract not installed")
                continue
            result = run_benchmark(options["reports"], options["seed"], mode)
            self.stdout.write(json.dumps(result))
