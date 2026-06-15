from django.contrib import admin

from .models import (
    AIAnalysisReport,
    AIAnalysisTask,
    CommoditySnapshot,
    DailyData,
    MarketSentiment,
    Portfolio,
    ReviewNote,
    RiskAlert,
    Stock,
)


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'market_type', 'category', 'industry')
    list_filter = ('market_type', 'category')
    search_fields = ('code', 'name')


@admin.register(DailyData)
class DailyDataAdmin(admin.ModelAdmin):
    list_display = ('stock', 'trade_date', 'close_price', 'volume')
    date_hierarchy = 'trade_date'


@admin.register(RiskAlert)
class RiskAlertAdmin(admin.ModelAdmin):
    list_display = ('stock', 'severity', 'category', 'title', 'suggestion', 'is_triggered', 'created_at')
    list_filter = ('severity', 'category', 'is_triggered')
    search_fields = ('stock__code', 'stock__name', 'title', 'description')


@admin.register(ReviewNote)
class ReviewNoteAdmin(admin.ModelAdmin):
    list_display = ('title', 'stock', 'author', 'trade_date', 'created_at')
    search_fields = ('title', 'content')


@admin.register(CommoditySnapshot)
class CommoditySnapshotAdmin(admin.ModelAdmin):
    list_display = ('trade_date', 'name', 'price', 'change_pct')
    list_filter = ('name',)


@admin.register(MarketSentiment)
class MarketSentimentAdmin(admin.ModelAdmin):
    list_display = ('trade_date', 'sentiment_score', 'up_days_streak', 'limit_up_count', 'avg_position_score', 'alert_level')
    date_hierarchy = 'trade_date'


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ('user', 'stock', 'hold_date')
    list_filter = ('hold_date',)
    search_fields = ('user__username', 'stock__code', 'stock__name')


@admin.register(AIAnalysisTask)
class AIAnalysisTaskAdmin(admin.ModelAdmin):
    list_display = ('stock', 'user', 'status', 'progress', 'source', 'created_at', 'completed_at')
    list_filter = ('status', 'source')
    search_fields = ('stock__code', 'stock__name', 'task_id', 'user__username')
    readonly_fields = ('task_id', 'raw_status', 'created_at', 'updated_at', 'completed_at')


@admin.register(AIAnalysisReport)
class AIAnalysisReportAdmin(admin.ModelAdmin):
    list_display = ('stock', 'user', 'score', 'trend_prediction', 'action', 'source', 'model_used', 'created_at')
    list_filter = ('source', 'action', 'created_at')
    search_fields = ('stock__code', 'stock__name', 'analysis_summary', 'query_id')
    readonly_fields = ('raw_report', 'created_at')
