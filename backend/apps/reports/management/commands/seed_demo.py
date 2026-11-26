from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.reports.demo import ADMIN_EMAIL, ADMIN_PASSWORD, DEMO_EMAIL, DEMO_PASSWORD, seed_demo


class Command(BaseCommand):
    help = "Create demo accounts with synthetic family profiles and lab reports."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--languages", default="en", help="Comma-separated, e.g. en,hi,es")

    def handle(self, *args: Any, **options: Any) -> None:
        languages = tuple(x.strip() for x in options["languages"].split(",") if x.strip())
        stats = seed_demo(languages)
        self.stdout.write(self.style.SUCCESS(f"Seeded {stats}"))
        self.stdout.write(f"  demo user : {DEMO_EMAIL} / {DEMO_PASSWORD}")
        self.stdout.write(f"  admin user: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
