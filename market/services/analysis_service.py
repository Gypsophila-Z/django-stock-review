from copy import deepcopy
from uuid import uuid4

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from market.models import AIAnalysisReport, AIAnalysisTask

from .demo_reports import get_demo_report
from .dsa_client import DSAClient, DSAClientError
from .report_mapper import (
    extract_history_items,
    extract_report_payload,
    find_first,
    map_report,
    normalize_progress,
    normalize_status,
)


def latest_report_for(stock, user):
    return (
        AIAnalysisReport.objects.filter(stock=stock)
        .filter(Q(user=user) | Q(source='demo'))
        .select_related('task')
        .order_by('-created_at')
        .first()
    )


def save_report(stock, user, payload, source='dsa', task=None):
    mapped = map_report(payload, stock, source=source)
    query_id = mapped.pop('query_id')
    existing = AIAnalysisReport.objects.filter(query_id=query_id).first()
    if existing and existing.user_id != user.id:
        query_id = f'{query_id}-{user.id}'

    defaults = {
        **mapped,
        'stock': stock,
        'user': user,
        'task': task,
    }
    report, _ = AIAnalysisReport.objects.update_or_create(query_id=query_id, defaults=defaults)
    return report


def create_fallback_task(stock, user, reason='DSA服务未连接'):
    cached = latest_report_for(stock, user)
    if cached and cached.source in {'dsa', 'cache'}:
        return AIAnalysisTask.objects.create(
            user=user,
            stock=stock,
            task_id=f'cache-{uuid4().hex}',
            status='completed',
            progress=100,
            message=f'{reason}，已继续展示最近一次缓存报告。',
            source='cache',
            completed_at=timezone.now(),
        )

    task = AIAnalysisTask.objects.create(
        user=user,
        stock=stock,
        task_id=f'demo-{uuid4().hex}',
        status='completed',
        progress=100,
        message=f'{reason}，已生成离线演示报告。',
        source='demo',
        completed_at=timezone.now(),
    )
    payload = get_demo_report(stock)
    save_report(stock, user, payload, source='demo', task=task)
    return task


def _best_completed_payload(client, task, status_payload):
    report_payload = extract_report_payload(status_payload)
    has_meaningful_report = any(
        find_first(report_payload, keys)
        for keys in (
            ['sentiment_score', 'ai_score', 'overall_score', 'score'],
            ['analysis_summary', 'summary', 'conclusion'],
            ['operation_advice', 'advice', 'recommendation'],
        )
    )
    if has_meaningful_report:
        return report_payload

    history_payload = client.get_history(task.stock.code, page=1, limit=5)
    items = extract_history_items(history_payload)
    if not items:
        return report_payload

    latest = items[0]
    record_id = None
    if isinstance(latest, dict):
        record_id = latest.get('id') or latest.get('record_id') or latest.get('query_id')
    if record_id:
        try:
            return client.get_history_detail(record_id)
        except DSAClientError:
            pass
    return latest if isinstance(latest, dict) else report_payload


def sync_task(task):
    if task.status in {'completed', 'failed'}:
        return task
    if task.source != 'dsa':
        return task

    client = DSAClient()
    payload = client.get_task_status(task.task_id)
    raw_status = find_first(payload, ['status', 'state', 'task_status'], task.status)
    status = normalize_status(raw_status)
    progress = normalize_progress(find_first(payload, ['progress', 'percent', 'percentage'], task.progress))
    message = str(find_first(payload, ['message', 'status_message', 'detail'], task.message) or '')[:255]
    error = str(find_first(payload, ['error', 'error_message'], '') or '')

    task.status = status
    task.progress = 100 if status == 'completed' else progress
    task.message = message or task.message
    task.error = error
    task.raw_status = payload if isinstance(payload, dict) else {'payload': payload}
    if status in {'completed', 'failed'}:
        task.completed_at = timezone.now()
    task.save()

    if status == 'completed' and not hasattr(task, 'report'):
        report_payload = _best_completed_payload(client, task, payload)
        save_report(task.stock, task.user, report_payload, source='dsa', task=task)
    return task


def start_analysis(stock, user):
    active = AIAnalysisTask.objects.filter(
        stock=stock,
        user=user,
        source='dsa',
        status__in=['pending', 'processing'],
    ).order_by('-created_at').first()
    if active:
        return active, False

    if not settings.DSA_ENABLED:
        return create_fallback_task(stock, user, 'DSA集成当前处于离线模式'), True

    try:
        response = DSAClient().start_analysis(stock.code)
        task_id = find_first(response, ['task_id'])
        if not task_id:
            accepted = find_first(response, ['accepted'], [])
            if isinstance(accepted, list) and accepted and isinstance(accepted[0], dict):
                task_id = accepted[0].get('task_id') or accepted[0].get('id')
        if not task_id:
            raise DSAClientError('DSA已接收请求，但响应中没有task_id。')
        task = AIAnalysisTask.objects.create(
            user=user,
            stock=stock,
            task_id=str(task_id),
            status='pending',
            progress=0,
            message='任务已提交，等待DSA分析引擎处理。',
            source='dsa',
            raw_status=response if isinstance(response, dict) else {'payload': response},
        )
        return task, True
    except DSAClientError as exc:
        if settings.DSA_DEMO_FALLBACK_ENABLED:
            return create_fallback_task(stock, user, str(exc)), True
        raise


def clone_report_payload(report):
    data = deepcopy(report.raw_report)
    if data:
        return data
    return {
        'sentiment_score': report.score,
        'sentiment_label': report.sentiment_label,
        'trend_prediction': report.trend_prediction,
        'operation_advice': report.operation_advice,
        'action': report.action,
        'analysis_summary': report.analysis_summary,
        'risk_alerts': report.risk_points,
        'catalysts': report.catalysts,
        'ideal_buy': report.ideal_buy,
        'secondary_buy': report.secondary_buy,
        'stop_loss': report.stop_loss,
        'take_profit': report.take_profit,
        'current_price': str(report.current_price) if report.current_price is not None else None,
        'change_pct': str(report.change_pct) if report.change_pct is not None else None,
        'model_used': report.model_used,
        'data_quality_score': report.data_quality_score,
    }
