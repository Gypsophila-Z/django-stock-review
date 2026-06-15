from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AIAnalysisReport, AIAnalysisTask, DailyData, Stock
from .services.analysis_service import start_analysis, sync_task
from .services.dsa_client import DSAClient
from .services.report_mapper import map_report


class ReportMapperTests(TestCase):
    def setUp(self):
        self.stock = Stock.objects.create(code='600000', name='测试银行', market_type='SH', industry='银行')

    def test_maps_nested_dsa_report(self):
        payload = {
            'result': {
                'summary': {
                    'sentiment_score': 81,
                    'trend_prediction': '看多',
                    'operation_advice': '持有',
                    'analysis_summary': '量价结构改善。',
                },
                'strategy': {'ideal_buy': '10.20', 'stop_loss': '9.60'},
                'details': {'risk_alerts': ['资金波动'], 'catalysts': ['业绩改善']},
                'meta': {'current_price': 10.8, 'change_pct': 1.25, 'model_used': 'test-model'},
            }
        }
        mapped = map_report(payload, self.stock)
        self.assertEqual(mapped['score'], 81)
        self.assertEqual(mapped['trend_prediction'], '看多')
        self.assertEqual(mapped['risk_points'], ['资金波动'])
        self.assertEqual(mapped['current_price'], Decimal('10.80'))


class AIIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('tester', password='testpass123')
        self.stock = Stock.objects.create(code='600519', name='贵州茅台', market_type='SH', industry='白酒')
        DailyData.objects.create(
            stock=self.stock,
            trade_date='2026-06-15',
            open=Decimal('1460'), close=Decimal('1468'), high=Decimal('1478'), low=Decimal('1452'), volume=10000,
        )
        self.client.force_login(self.user)

    def test_pages_render(self):
        for url in (
            reverse('market:dashboard'),
            reverse('market:stock_detail', args=[self.stock.pk]),
            reverse('market:analysis_tasks'),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)

    @override_settings(DSA_ENABLED=False, DSA_DEMO_FALLBACK_ENABLED=True)
    def test_offline_analysis_creates_demo_report(self):
        response = self.client.post(reverse('market:start_ai_analysis', args=[self.stock.pk]))
        self.assertEqual(response.status_code, 302)
        task = AIAnalysisTask.objects.get(user=self.user, stock=self.stock)
        self.assertEqual(task.status, 'completed')
        self.assertEqual(task.source, 'demo')
        self.assertTrue(AIAnalysisReport.objects.filter(task=task, source='demo').exists())

    @override_settings(DSA_ENABLED=True, DSA_DEMO_FALLBACK_ENABLED=False)
    @patch.object(DSAClient, 'start_analysis', return_value={'task_id': 'task-test-001'})
    def test_real_mode_submits_dsa_task(self, mocked_start):
        task, created = start_analysis(self.stock, self.user)
        self.assertTrue(created)
        self.assertEqual(task.source, 'dsa')
        self.assertEqual(task.status, 'pending')
        self.assertEqual(task.task_id, 'task-test-001')
        mocked_start.assert_called_once_with('600519')

    @override_settings(DSA_ENABLED=True)
    @patch.object(DSAClient, 'get_task_status')
    def test_completed_status_is_saved_as_report(self, mocked_status):
        mocked_status.return_value = {
            'task_id': 'task-test-002',
            'status': 'completed',
            'progress': 100,
            'result': {
                'summary': {
                    'sentiment_score': 76,
                    'trend_prediction': '震荡偏强',
                    'operation_advice': '持有观察',
                    'analysis_summary': '测试报告。',
                },
                'details': {'risk_alerts': ['测试风险']},
            },
        }
        task = AIAnalysisTask.objects.create(
            user=self.user,
            stock=self.stock,
            task_id='task-test-002',
            source='dsa',
            status='processing',
            progress=50,
        )
        sync_task(task)
        task.refresh_from_db()
        self.assertEqual(task.status, 'completed')
        self.assertEqual(task.report.score, 76)
        self.assertEqual(task.report.risk_points, ['测试风险'])
