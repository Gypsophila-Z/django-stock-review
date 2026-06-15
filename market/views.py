import json
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Prefetch, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReviewNoteForm
from .models import (
    AIAnalysisReport,
    AIAnalysisTask,
    CommoditySnapshot,
    MarketSentiment,
    Portfolio,
    ReviewNote,
    RiskAlert,
    Stock,
)
from .services.analysis_service import latest_report_for, start_analysis, sync_task
from .services.demo_reports import get_demo_report
from .services.dsa_client import DSAClientError


SEVERITY_META = {
    'P0': {'color': 'danger', 'icon': 'bi-shield-fill-exclamation', 'label': '致命'},
    'P1': {'color': 'warning', 'icon': 'bi-exclamation-triangle-fill', 'label': '严重'},
    'P2': {'color': 'info', 'icon': 'bi-info-circle-fill', 'label': '警告'},
}

COMMODITY_META = {
    'XAU': {'label': '黄金', 'icon': 'bi-gem', 'badge': '避险', 'badge_class': 'badge-gold'},
    'XAG': {'label': '白银', 'icon': 'bi-circle-half', 'badge': '工业+避险', 'badge_class': 'badge-silver'},
    'WTI': {'label': '原油', 'icon': 'bi-droplet-fill', 'badge': '通胀', 'badge_class': 'badge-oil'},
    'IXIC': {'label': '纳斯达克', 'icon': 'bi-cpu-fill', 'badge': '科技', 'badge_class': 'badge-tech'},
}


def _severity_order():
    return Case(
        When(severity='P0', then=Value(0)),
        When(severity='P1', then=Value(1)),
        When(severity='P2', then=Value(2)),
        default=Value(3),
        output_field=IntegerField(),
    )


def _latest_price(stock, fallback_price='0'):
    latest = stock.daily_data.order_by('-trade_date').first()
    previous = stock.daily_data.order_by('-trade_date')[1:2].first()
    if latest:
        price = latest.close
        base = previous.close if previous else latest.open
        change = ((price - base) / base * 100) if base else Decimal('0')
        return price, change
    return Decimal(str(fallback_price)), Decimal('0')


def _report_view_data(stock, user):
    report = latest_report_for(stock, user)
    if report:
        return report, {
            'score': report.score if report.score is not None else 68,
            'sentiment_label': report.sentiment_label or '中性',
            'trend_prediction': report.trend_prediction or '中性',
            'operation_advice': report.operation_advice or '等待更多信号确认。',
            'action': report.action or '观察',
            'analysis_summary': report.analysis_summary or '暂无摘要。',
            'risk_points': report.risk_points or [],
            'catalysts': report.catalysts or [],
            'ideal_buy': report.ideal_buy or '--',
            'secondary_buy': report.secondary_buy or '--',
            'stop_loss': report.stop_loss or '--',
            'take_profit': report.take_profit or '--',
            'current_price': report.current_price,
            'change_pct': report.change_pct,
            'model_used': report.model_used or '--',
            'data_quality_score': report.data_quality_score,
            'news_summary': report.news_summary,
            'financial_summary': report.financial_summary,
            'source': report.source,
            'source_display': report.get_source_display(),
            'source_badge_class': report.source_badge_class,
            'created_at': report.created_at,
        }
    demo = get_demo_report(stock)
    return None, {
        **demo,
        'source_display': '页面预览数据',
        'source_badge_class': 'secondary',
        'created_at': None,
    }


@login_required
def dashboard(request):
    sentiment = MarketSentiment.objects.order_by('-trade_date').first()
    if sentiment is None:
        sentiment = MarketSentiment(
            sentiment_score=35,
            up_days_streak=2,
            limit_up_count=45,
            avg_position_score=82,
            alert_level='normal',
        )

    severity_order = _severity_order()
    risk_alerts = list(
        RiskAlert.objects.filter(is_triggered=True)
        .select_related('stock')
        .annotate(severity_rank=severity_order)
        .order_by('severity_rank', '-created_at')[:10]
    )
    for alert in risk_alerts:
        alert.ui = SEVERITY_META.get(alert.severity, SEVERITY_META['P2'])

    portfolio_qs = (
        Portfolio.objects.filter(user=request.user)
        .select_related('stock')
        .prefetch_related(
            Prefetch(
                'stock__alerts',
                queryset=RiskAlert.objects.filter(is_triggered=True).annotate(
                    severity_rank=severity_order
                ).order_by('severity_rank', '-created_at'),
                to_attr='triggered_alerts',
            )
        )
    )
    portfolio_items = []
    for item in portfolio_qs:
        top_alert = item.stock.triggered_alerts[0] if item.stock.triggered_alerts else None
        meta = SEVERITY_META.get(top_alert.severity, {}) if top_alert else {
            'color': 'success', 'icon': 'bi-check-circle-fill', 'label': '安全'
        }
        _, report_data = _report_view_data(item.stock, request.user)
        portfolio_items.append({'item': item, 'top_alert': top_alert, 'ui': meta, 'report': report_data})

    latest_by_name = {}
    for snapshot in CommoditySnapshot.objects.order_by('-trade_date', '-id'):
        latest_by_name.setdefault(snapshot.name, snapshot)
        if len(latest_by_name) == 4:
            break
    commodity_defaults = {
        'XAU': ('2345.80', '0.85', '美联储降息预期升温，黄金突破前高'),
        'XAG': ('29.45', '1.20', '金银比79.6，白银弹性释放'),
        'WTI': ('85.42', '2.15', '突破85关口，地缘风险+夏季需求'),
        'IXIC': ('18234.50', '-0.35', '英伟达回调，AI板块获利了结'),
    }
    commodities = []
    for code in ('XAU', 'XAG', 'WTI', 'IXIC'):
        snapshot = latest_by_name.get(code)
        price, change, note = commodity_defaults[code]
        commodities.append({
            'code': code,
            'price': snapshot.price if snapshot else Decimal(price),
            'change_pct': snapshot.change_pct if snapshot else Decimal(change),
            'note': snapshot.note if snapshot else note,
            **COMMODITY_META[code],
        })

    latest_reviews = ReviewNote.objects.select_related('stock', 'author').order_by('-created_at')[:3]

    fallback_prices = {
        '600519': '1468.00', '300750': '206.50', '601111': '7.32',
        '600547': '28.60', '000001': '11.25',
    }
    stocks = Stock.objects.filter(code__in=fallback_prices).prefetch_related('daily_data', 'alerts')
    stocks_by_code = {stock.code: stock for stock in stocks}
    stock_rows = []
    scores = []
    for code in ('600519', '300750', '601111', '600547', '000001'):
        stock = stocks_by_code.get(code)
        if not stock:
            continue
        report_obj, report = _report_view_data(stock, request.user)
        price, calculated_change = _latest_price(stock, fallback_prices[code])
        if report.get('current_price') is not None:
            price = report['current_price']
        change = report.get('change_pct') if report.get('change_pct') is not None else calculated_change
        active_alert = stock.alerts.filter(is_triggered=True).annotate(
            severity_rank=severity_order
        ).order_by('severity_rank', '-created_at').first()
        risk = active_alert.severity if active_alert else '安全'
        risk_class = SEVERITY_META.get(risk, {'color': 'success'})['color']
        score = report.get('score') or 68
        scores.append(score)
        stock_rows.append({
            'stock': stock,
            'price': price,
            'change': change,
            'score': score,
            'risk': risk,
            'risk_class': risk_class,
            'trend': report.get('trend_prediction'),
            'action': report.get('action'),
            'source': report.get('source'),
            'source_display': report.get('source_display'),
            'report': report_obj,
        })

    recent_tasks = AIAnalysisTask.objects.filter(user=request.user).select_related('stock').order_by('-created_at')[:5]
    ai_average_score = round(sum(scores) / len(scores)) if scores else 68
    context = {
        'sentiment': sentiment,
        'risk_alerts': risk_alerts,
        'portfolio_items': portfolio_items,
        'commodities': commodities,
        'latest_reviews': latest_reviews,
        'stock_rows': stock_rows,
        'recent_tasks': recent_tasks,
        'ai_average_score': ai_average_score,
        'dsa_enabled': settings.DSA_ENABLED,
    }
    return render(request, 'market/dashboard.html', context)


@login_required
def stock_detail(request, stock_id):
    stock = get_object_or_404(Stock, pk=stock_id)
    daily_data_desc = list(stock.daily_data.order_by('-trade_date')[:30])
    daily_data = list(reversed(daily_data_desc))
    reviews = stock.reviews.select_related('author').order_by('-created_at')
    risk_alerts = stock.alerts.filter(is_triggered=True).order_by('severity', '-created_at')
    report_obj, ai_report = _report_view_data(stock, request.user)
    report_history = (
        AIAnalysisReport.objects.filter(stock=stock)
        .filter(Q(user=request.user) | Q(source='demo'))
        .order_by('-created_at')[:6]
    )
    active_task = AIAnalysisTask.objects.filter(
        stock=stock,
        user=request.user,
        status__in=['pending', 'processing'],
    ).order_by('-created_at').first()
    requested_task_id = request.GET.get('task')
    if requested_task_id:
        active_task = AIAnalysisTask.objects.filter(pk=requested_task_id, user=request.user, stock=stock).first() or active_task

    if daily_data_desc:
        current_price = daily_data_desc[0].close
        previous_close = daily_data_desc[1].close if len(daily_data_desc) > 1 else daily_data_desc[0].open
        change_pct = ((current_price - previous_close) / previous_close * 100) if previous_close else Decimal('0')
    else:
        fallback = {
            '600519': Decimal('1468.00'), '300750': Decimal('206.50'),
            '601111': Decimal('7.32'), '600547': Decimal('28.60'), '000001': Decimal('11.25')
        }
        current_price = fallback.get(stock.code, Decimal('0'))
        change_pct = Decimal('0')
    if ai_report.get('current_price') is not None:
        current_price = ai_report['current_price']
    if ai_report.get('change_pct') is not None:
        change_pct = ai_report['change_pct']

    chart_dates = [item.trade_date.strftime('%m-%d') for item in daily_data]
    chart_values = [
        [float(item.open), float(item.close), float(item.low), float(item.high)]
        for item in daily_data
    ]
    volumes = [item.volume for item in daily_data]

    context = {
        'stock': stock,
        'daily_data': daily_data,
        'recent_daily_data': daily_data_desc[:5],
        'reviews': reviews,
        'risk_alerts': risk_alerts,
        'ai_report': ai_report,
        'report_obj': report_obj,
        'report_history': report_history,
        'active_task': active_task,
        'dsa_enabled': settings.DSA_ENABLED,
        'current_price': current_price,
        'change_pct': change_pct,
        'chart_dates_json': json.dumps(chart_dates, ensure_ascii=False),
        'chart_values_json': json.dumps(chart_values, ensure_ascii=False),
        'volumes_json': json.dumps(volumes),
        'open_ai_tab': request.GET.get('tab') == 'ai' or bool(requested_task_id),
    }
    return render(request, 'market/stock_detail.html', context)


@login_required
def start_ai_analysis(request, stock_id):
    stock = get_object_or_404(Stock, pk=stock_id)
    if request.method != 'POST':
        return redirect('market:stock_detail', stock_id=stock.pk)
    try:
        task, created = start_analysis(stock, request.user)
        if task.source == 'dsa' and task.status in {'pending', 'processing'}:
            messages.success(request, 'AI分析任务已提交，页面将自动刷新进度。' if created else '该股票已有分析任务正在运行。')
        elif task.source == 'cache':
            messages.warning(request, task.message)
        else:
            messages.info(request, task.message)
        return redirect(f"{redirect('market:stock_detail', stock_id=stock.pk).url}?tab=ai&task={task.pk}")
    except DSAClientError as exc:
        messages.error(request, str(exc))
        return redirect(f"{redirect('market:stock_detail', stock_id=stock.pk).url}?tab=ai")


@login_required
def ai_task_status(request, pk):
    task = get_object_or_404(AIAnalysisTask.objects.select_related('stock'), pk=pk, user=request.user)
    if task.status not in {'completed', 'failed'} and task.source == 'dsa':
        try:
            task = sync_task(task)
        except DSAClientError as exc:
            task.error = str(exc)
            task.message = '暂时无法连接DSA，保留当前任务状态。'
            task.save(update_fields=['error', 'message', 'updated_at'])
    report = getattr(task, 'report', None)
    report_id = report.pk if report else None
    return JsonResponse({
        'id': task.pk,
        'task_id': task.task_id,
        'status': task.status,
        'status_display': task.get_status_display(),
        'progress': task.progress,
        'message': task.message,
        'error': task.error,
        'source': task.source,
        'source_display': task.get_source_display(),
        'report_id': report_id,
        'detail_url': redirect('market:stock_detail', stock_id=task.stock_id).url + '?tab=ai',
    })


@login_required
def analysis_tasks(request):
    tasks = AIAnalysisTask.objects.filter(user=request.user).select_related('stock').order_by('-created_at')
    status_filter = request.GET.get('status', '').strip()
    if status_filter in {'pending', 'processing', 'completed', 'failed'}:
        tasks = tasks.filter(status=status_filter)
    paginator = Paginator(tasks, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'market/analysis_tasks.html', {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'dsa_enabled': settings.DSA_ENABLED,
    })


@login_required
def add_review(request, stock_id):
    stock = get_object_or_404(Stock, pk=stock_id)
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        trade_date = request.POST.get('trade_date', '').strip()
        tags = request.POST.get('tags', '').strip()
        image = request.FILES.get('image')
        if title and content and trade_date:
            ReviewNote.objects.create(
                stock=stock,
                title=title,
                content=content,
                trade_date=trade_date,
                image=image,
                tags=tags,
                author=request.user,
            )
            messages.success(request, '复盘笔记已保存。')
        else:
            messages.error(request, '标题、内容和交易日期不能为空。')
    return redirect('market:stock_detail', stock_id=stock.pk)


@login_required
def review_list(request):
    notes = ReviewNote.objects.select_related('stock', 'author').order_by('-created_at')
    paginator = Paginator(notes, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'market/review_list.html', {'page_obj': page_obj})


@login_required
def review_create(request):
    if request.method == 'POST':
        form = ReviewNoteForm(request.POST, request.FILES)
        if form.is_valid():
            note = form.save(commit=False)
            note.author = request.user
            note.save()
            messages.success(request, '复盘笔记已创建。')
            return redirect('market:review_list')
    else:
        form = ReviewNoteForm()
    return render(request, 'market/review_form.html', {'form': form, 'is_new': True})


@login_required
def review_edit(request, pk):
    note = get_object_or_404(ReviewNote, pk=pk, author=request.user)
    if request.method == 'POST':
        form = ReviewNoteForm(request.POST, request.FILES, instance=note)
        if form.is_valid():
            form.save()
            messages.success(request, '复盘笔记已更新。')
            return redirect('market:review_list')
    else:
        form = ReviewNoteForm(instance=note)
    return render(request, 'market/review_form.html', {'form': form, 'is_new': False, 'note': note})


def register(request):
    if request.user.is_authenticated:
        return redirect('/')
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('/')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})
