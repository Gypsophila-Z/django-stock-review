import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'stockreview.settings')

import django

django.setup()

from django.contrib.auth.models import User
from django.utils import timezone
from market.models import (
    AIAnalysisTask,
    CommoditySnapshot,
    DailyData,
    MarketSentiment,
    Portfolio,
    ReviewNote,
    RiskAlert,
    Stock,
)
from market.services.analysis_service import save_report
from market.services.demo_reports import get_demo_report


def main():
    stock_data = [
        ('600519', '贵州茅台', 'SH', 'stock', '白酒'),
        ('300750', '宁德时代', 'SZ', 'stock', '锂电'),
        ('601111', '中国国航', 'SH', 'stock', '航空'),
        ('600547', '山东黄金', 'SH', 'gold', '黄金'),
        ('000001', '平安银行', 'SZ', 'stock', '银行'),
    ]
    stocks = {}
    for code, name, market_type, category, industry in stock_data:
        stock, _ = Stock.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'market_type': market_type,
                'category': category,
                'industry': industry,
            },
        )
        stocks[code] = stock

    daily_rows = [
        ('2026-06-09', '27.2', '27.8', '27.0', '27.5', 1200000),
        ('2026-06-10', '27.5', '27.9', '27.3', '27.7', 1350000),
        ('2026-06-11', '27.7', '28.1', '27.5', '27.9', 1100000),
        ('2026-06-12', '27.9', '28.3', '27.7', '28.0', 1500000),
        ('2026-06-13', '28.0', '28.2', '27.6', '27.8', 1300000),
        ('2026-06-14', '27.8', '28.5', '27.7', '28.3', 1600000),
        ('2026-06-15', '28.3', '29.0', '28.1', '28.6', 1800000),
    ]
    for trade_date, open_price, high_price, low_price, close_price, volume in daily_rows:
        DailyData.objects.update_or_create(
            stock=stocks['600547'],
            trade_date=date.fromisoformat(trade_date),
            defaults={
                'open': Decimal(open_price),
                'close': Decimal(close_price),
                'high': Decimal(high_price),
                'low': Decimal(low_price),
                'volume': volume,
            },
        )

    alerts = [
        ('600519', 'P0', 'regulatory', '监管问询', '收到交易所年报问询函，要求说明业绩下滑原因', '无条件规避'),
        ('000001', 'P1', 'fund_flow', '资金流出', '主力资金连续3日净流出2.34亿', '考虑减仓'),
        ('601111', 'P2', 'commodity', '商品冲击', 'WTI原油突破85美元，持仓航空股燃油成本承压，黄金股受益', '关注跟踪'),
    ]
    for code, severity, category, title, description, suggestion in alerts:
        RiskAlert.objects.update_or_create(
            stock=stocks[code],
            title=title,
            defaults={
                'severity': severity,
                'category': category,
                'description': description,
                'suggestion': suggestion,
                'is_triggered': True,
            },
        )

    MarketSentiment.objects.update_or_create(
        trade_date=date(2026, 6, 15),
        defaults={
            'sentiment_score': 35,
            'up_days_streak': 2,
            'limit_up_count': 45,
            'avg_position_score': 82,
            'alert_level': 'normal',
        },
    )

    commodity_rows = [
        ('XAU', '2345.80', '0.85', '美联储降息预期升温，黄金突破前高'),
        ('XAG', '29.45', '1.20', '金银比79.6，白银弹性释放'),
        ('WTI', '85.42', '2.15', '突破85关口，地缘风险+夏季需求'),
        ('IXIC', '18234.50', '-0.35', '英伟达回调，AI板块获利了结'),
    ]
    for name, price, change_pct, note in commodity_rows:
        CommoditySnapshot.objects.update_or_create(
            trade_date=date(2026, 6, 15),
            name=name,
            defaults={
                'price': Decimal(price),
                'change_pct': Decimal(change_pct),
                'note': note,
            },
        )

    user = User.objects.filter(pk=1).first()
    if user is None:
        user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        print('已创建演示管理员：admin / admin123')
    else:
        print(f'使用现有 user_id=1 用户：{user.username}')

    for stock in stocks.values():
        Portfolio.objects.update_or_create(
            user=user,
            stock=stock,
            defaults={'hold_date': date(2026, 1, 1)},
        )

    for stock in stocks.values():
        task, _ = AIAnalysisTask.objects.update_or_create(
            task_id=f'demo-seed-task-{stock.code}-{user.pk}',
            defaults={
                'user': user,
                'stock': stock,
                'status': 'completed',
                'progress': 100,
                'message': '预置离线演示分析已完成。',
                'source': 'demo',
                'completed_at': timezone.now(),
            },
        )
        payload = get_demo_report(stock)
        payload['query_id'] = f'demo-seed-{stock.code}-{user.pk}'
        save_report(stock, user, payload, source='demo', task=task)

    review_rows = [
        ('600547', '黄金突破前高，山东黄金跟涨', '黄金价格创阶段新高，山东黄金放量跟涨。继续观察29元压力位与成交量配合。', date(2026, 6, 15), '黄金,突破'),
        ('601111', '原油突破85，航空股承压', 'WTI原油突破85美元，航空公司燃油成本预期上升，短线控制仓位。', date(2026, 6, 14), '原油,风险'),
        ('300750', '宁德时代突破箱体', '股价突破近期箱体上沿，量能温和放大，关注回踩确认与板块联动。', date(2026, 6, 13), '锂电,突破'),
    ]
    for code, title, content, trade_date, tags in review_rows:
        ReviewNote.objects.update_or_create(
            author=user,
            title=title,
            defaults={
                'stock': stocks[code],
                'content': content,
                'trade_date': trade_date,
                'tags': tags,
            },
        )

    print('演示数据导入完成。')


if __name__ == '__main__':
    main()
