from typing import Any

from django.core.management.base import BaseCommand

from apps.medical.loader import sync_reference_data


class Command(BaseCommand):
    help = "Load/refresh the curated biomarker reference dataset and RAG knowledge base."

    def handle(self, *args: Any, **options: Any) -> None:
        stats = sync_reference_data()
        self.stdout.write(self.style.SUCCESS(f"Reference data synced: {stats}"))
