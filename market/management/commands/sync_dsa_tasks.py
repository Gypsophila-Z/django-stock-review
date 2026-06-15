from django.core.management.base import BaseCommand

from market.models import AIAnalysisTask
from market.services.analysis_service import sync_task
from market.services.dsa_client import DSAClientError


class Command(BaseCommand):
    help = '同步所有等待中或分析中的DSA任务状态。'

    def handle(self, *args, **options):
        tasks = AIAnalysisTask.objects.filter(source='dsa', status__in=['pending', 'processing']).select_related('stock', 'user')
        if not tasks.exists():
            self.stdout.write(self.style.WARNING('没有需要同步的DSA任务。'))
            return
        for task in tasks:
            try:
                sync_task(task)
                self.stdout.write(f'{task.stock.code}: {task.status} {task.progress}%')
            except DSAClientError as exc:
                self.stderr.write(f'{task.stock.code}: {exc}')
