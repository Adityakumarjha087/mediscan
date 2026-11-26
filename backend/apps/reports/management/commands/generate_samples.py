from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.reports.synthetic import DEMO_SCENARIOS, Row, demo_report, render_pdf, render_png


class Command(BaseCommand):
    help = "Write the synthetic demo lab reports to disk as PDF (+ PNG scan) files."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--out", default="sample_data")

    def handle(self, *args: Any, **options: Any) -> None:
        out = Path(options["out"])
        out.mkdir(parents=True, exist_ok=True)
        count = 0
        for scenario in DEMO_SCENARIOS:
            meta: dict[str, Any] = scenario["profile"]  # type: ignore[assignment]
            slug = str(meta["display_name"]).split()[0].lower()
            for date, rows in scenario["reports"]:  # type: ignore[attr-defined]
                pdf = render_pdf(
                    demo_report(list[Row](rows), date, meta["display_name"], meta["sex"])
                )
                (out / f"{slug}-{date}.pdf").write_bytes(pdf)
                (out / f"{slug}-{date}-scan.png").write_bytes(render_png(pdf))
                count += 1
        self.stdout.write(self.style.SUCCESS(f"Wrote {count} PDF + PNG pairs to {out}"))
