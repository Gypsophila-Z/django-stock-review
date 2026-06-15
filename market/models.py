from django.contrib.auth.models import User
from django.db import models


class Stock(models.Model):
    MARKET_TYPE_CHOICES = [
        ('SH', '沪市'),
        ('SZ', '深市'),
        ('FUT', '期货'),
    ]
    CATEGORY_CHOICES = [
        ('stock', 'A股'),
        ('gold', '黄金'),
        ('silver', '白银'),
        ('oil', '原油'),
        ('nas', '纳斯达克'),
    ]

    code = models.CharField('代码', max_length=10, unique=True)
    name = models.CharField('名称', max_length=50)
    market_type = models.CharField('市场类型', max_length=5, choices=MARKET_TYPE_CHOICES)
    category = models.CharField('分类', max_length=20, choices=CATEGORY_CHOICES, default='stock')
    industry = models.CharField('行业', max_length=50, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '股票'
        verbose_name_plural = '股票'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class DailyData(models.Model):
    stock = models.ForeignKey(Stock, verbose_name='股票', related_name='daily_data', on_delete=models.CASCADE)
    trade_date = models.DateField('交易日期')
    open = models.DecimalField('开盘价', max_digits=10, decimal_places=2)
    close = models.DecimalField('收盘价', max_digits=10, decimal_places=2)
    high = models.DecimalField('最高价', max_digits=10, decimal_places=2)
    low = models.DecimalField('最低价', max_digits=10, decimal_places=2)
    volume = models.BigIntegerField('成交量')

    class Meta:
        verbose_name = '日线数据'
        verbose_name_plural = '日线数据'
        ordering = ['-trade_date']
        constraints = [
            models.UniqueConstraint(fields=['stock', 'trade_date'], name='unique_stock_trade_date')
        ]

    def __str__(self):
        return f'{self.stock.code} {self.trade_date}'

    @property
    def close_price(self):
        return self.close


class ReviewNote(models.Model):
    stock = models.ForeignKey(
        Stock,
        verbose_name='股票',
        related_name='reviews',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField('标题', max_length=100)
    content = models.TextField('复盘内容')
    trade_date = models.DateField('交易日期')
    image = models.ImageField('复盘图片', upload_to='review_img/', blank=True, null=True)
    tags = models.CharField('标签', max_length=100, blank=True)
    author = models.ForeignKey(User, verbose_name='作者', related_name='review_notes', on_delete=models.CASCADE)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '复盘笔记'
        verbose_name_plural = '复盘笔记'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.replace('，', ',').split(',') if tag.strip()]


class RiskAlert(models.Model):
    SEVERITY_CHOICES = [
        ('P0', '致命'),
        ('P1', '严重'),
        ('P2', '警告'),
    ]
    CATEGORY_CHOICES = [
        ('fund_flow', '资金流向'),
        ('shareholder', '股东变化'),
        ('regulatory', '监管风险'),
        ('earnings', '业绩风险'),
        ('commodity', '商品影响'),
    ]

    stock = models.ForeignKey(
        Stock,
        verbose_name='关联股票',
        related_name='alerts',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    category = models.CharField('风险类别', max_length=20, choices=CATEGORY_CHOICES)
    severity = models.CharField('严重程度', max_length=2, choices=SEVERITY_CHOICES)
    title = models.CharField('标题', max_length=100)
    description = models.TextField('风险描述')
    suggestion = models.CharField('操作建议', max_length=50)
    is_triggered = models.BooleanField('是否触发', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '风险警报'
        verbose_name_plural = '风险警报'
        ordering = ['severity', '-created_at']

    def __str__(self):
        stock_name = self.stock.name if self.stock else '全市场'
        return f'{self.severity} {stock_name} {self.title}'


class MarketSentiment(models.Model):
    ALERT_LEVEL_CHOICES = [
        ('normal', '正常'),
        ('caution', '谨慎'),
        ('danger', '危险'),
    ]

    trade_date = models.DateField('交易日期', unique=True)
    sentiment_score = models.IntegerField('情绪指数', default=50)
    up_days_streak = models.IntegerField('连续普涨天数', default=0)
    limit_up_count = models.IntegerField('涨停家数', default=0)
    avg_position_score = models.IntegerField('持仓评分均值', default=50)
    alert_level = models.CharField('警报等级', max_length=10, choices=ALERT_LEVEL_CHOICES, default='normal')

    class Meta:
        verbose_name = '市场情绪'
        verbose_name_plural = '市场情绪'
        ordering = ['-trade_date']

    def __str__(self):
        return f'{self.trade_date} 情绪指数 {self.sentiment_score}'


class CommoditySnapshot(models.Model):
    NAME_CHOICES = [
        ('XAU', '黄金'),
        ('XAG', '白银'),
        ('WTI', 'WTI原油'),
        ('IXIC', '纳斯达克'),
    ]

    trade_date = models.DateField('交易日期')
    name = models.CharField('品种', max_length=20, choices=NAME_CHOICES)
    price = models.DecimalField('价格', max_digits=15, decimal_places=2)
    change_pct = models.DecimalField('涨跌幅', max_digits=6, decimal_places=2)
    note = models.CharField('备注', max_length=200, blank=True)

    class Meta:
        verbose_name = '全球商品快照'
        verbose_name_plural = '全球商品快照'
        ordering = ['-trade_date', 'name']
        constraints = [
            models.UniqueConstraint(fields=['trade_date', 'name'], name='unique_commodity_trade_date_name')
        ]

    def __str__(self):
        return f'{self.trade_date} {self.get_name_display()}'


class Portfolio(models.Model):
    user = models.ForeignKey(User, verbose_name='用户', related_name='portfolios', on_delete=models.CASCADE)
    stock = models.ForeignKey(Stock, verbose_name='股票', related_name='portfolio_items', on_delete=models.CASCADE)
    hold_date = models.DateField('持仓日期')

    class Meta:
        verbose_name = '持仓'
        verbose_name_plural = '持仓'
        constraints = [
            models.UniqueConstraint(fields=['user', 'stock'], name='unique_user_stock_portfolio')
        ]

    def __str__(self):
        return f'{self.user.username} - {self.stock.name}'


class AIAnalysisTask(models.Model):
    STATUS_CHOICES = [
        ('pending', '等待中'),
        ('processing', '分析中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    ]
    SOURCE_CHOICES = [
        ('dsa', 'DSA真实分析'),
        ('demo', '离线演示'),
        ('cache', '缓存报告'),
    ]

    user = models.ForeignKey(User, verbose_name='用户', related_name='ai_analysis_tasks', on_delete=models.CASCADE)
    stock = models.ForeignKey(Stock, verbose_name='股票', related_name='ai_tasks', on_delete=models.CASCADE)
    task_id = models.CharField('外部任务ID', max_length=120, unique=True)
    status = models.CharField('任务状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    progress = models.PositiveSmallIntegerField('进度', default=0)
    message = models.CharField('状态说明', max_length=255, blank=True)
    error = models.TextField('错误信息', blank=True)
    source = models.CharField('任务来源', max_length=10, choices=SOURCE_CHOICES, default='dsa')
    raw_status = models.JSONField('原始状态数据', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    completed_at = models.DateTimeField('完成时间', null=True, blank=True)

    class Meta:
        verbose_name = 'AI分析任务'
        verbose_name_plural = 'AI分析任务'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.stock.code} {self.get_status_display()} {self.progress}%'


class AIAnalysisReport(models.Model):
    SOURCE_CHOICES = AIAnalysisTask.SOURCE_CHOICES

    stock = models.ForeignKey(Stock, verbose_name='股票', related_name='ai_reports', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='用户', related_name='ai_analysis_reports', on_delete=models.CASCADE)
    task = models.OneToOneField(
        AIAnalysisTask,
        verbose_name='分析任务',
        related_name='report',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    query_id = models.CharField('报告标识', max_length=120, unique=True)
    source = models.CharField('报告来源', max_length=10, choices=SOURCE_CHOICES, default='dsa')
    score = models.IntegerField('AI评分', null=True, blank=True)
    sentiment_label = models.CharField('情绪标签', max_length=50, blank=True)
    trend_prediction = models.CharField('趋势判断', max_length=100, blank=True)
    operation_advice = models.CharField('操作建议', max_length=120, blank=True)
    action = models.CharField('操作方向', max_length=50, blank=True)
    analysis_summary = models.TextField('分析摘要', blank=True)
    risk_points = models.JSONField('风险点', default=list, blank=True)
    catalysts = models.JSONField('利好催化', default=list, blank=True)
    ideal_buy = models.CharField('理想买入价', max_length=50, blank=True)
    secondary_buy = models.CharField('第二买入价', max_length=50, blank=True)
    stop_loss = models.CharField('止损价', max_length=50, blank=True)
    take_profit = models.CharField('止盈价', max_length=50, blank=True)
    current_price = models.DecimalField('分析时价格', max_digits=15, decimal_places=2, null=True, blank=True)
    change_pct = models.DecimalField('分析时涨跌幅', max_digits=8, decimal_places=2, null=True, blank=True)
    model_used = models.CharField('使用模型', max_length=120, blank=True)
    data_quality_score = models.IntegerField('数据质量评分', null=True, blank=True)
    news_summary = models.TextField('新闻摘要', blank=True)
    financial_summary = models.TextField('基本面摘要', blank=True)
    report_markdown = models.TextField('完整Markdown报告', blank=True)
    raw_report = models.JSONField('原始报告', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = 'AI分析报告'
        verbose_name_plural = 'AI分析报告'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.stock.code} AI评分 {self.score if self.score is not None else "--"}'

    @property
    def source_badge_class(self):
        return {'dsa': 'success', 'cache': 'info', 'demo': 'warning'}.get(self.source, 'secondary')

    @property
    def score_class(self):
        if self.score is None:
            return 'secondary'
        if self.score >= 80:
            return 'success'
        if self.score >= 60:
            return 'primary'
        if self.score >= 40:
            return 'warning'
        return 'danger'
