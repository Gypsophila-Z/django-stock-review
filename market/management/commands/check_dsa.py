from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from market.services.dsa_client import DSAClient, DSAClientError


class Command(BaseCommand):
    help = '检查StockReview与Daily Stock Analysis FastAPI的连接。'

    def handle(self, *args, **options):
        self.stdout.write(f'DSA_ENABLED={settings.DSA_ENABLED}')
        self.stdout.write(f'DSA_API_URL={settings.DSA_API_URL}')
        try:
            payload = DSAClient().health()
        except DSAClientError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f'DSA连接正常：{payload}'))
