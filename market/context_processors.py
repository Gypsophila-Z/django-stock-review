from datetime import time

from django.conf import settings
from django.utils import timezone

from .models import AIAnalysisTask


def global_terminal_context(request):
    now = timezone.localtime()
    weekday = now.weekday()
    current_time = now.time().replace(tzinfo=None)
    if weekday < 5 and (time(9, 30) <= current_time <= time(11, 30) or time(13, 0) <= current_time <= time(15, 0)):
        market_status = {'label': '交易中', 'class': 'success', 'icon': 'bi-broadcast'}
    elif weekday < 5 and time(11, 30) < current_time < time(13, 0):
        market_status = {'label': '午间休市', 'class': 'warning', 'icon': 'bi-pause-circle'}
    else:
        market_status = {'label': '已收盘', 'class': 'secondary', 'icon': 'bi-moon-stars'}

    pending_count = 0
    if request.user.is_authenticated:
        pending_count = AIAnalysisTask.objects.filter(
            user=request.user,
            status__in=['pending', 'processing'],
        ).count()
    return {
        'dsa_enabled': settings.DSA_ENABLED,
        'market_status': market_status,
        'pending_ai_task_count': pending_count,
    }
