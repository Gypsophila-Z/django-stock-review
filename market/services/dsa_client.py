import requests
from django.conf import settings


class DSAClientError(RuntimeError):
    pass


class DSAClient:
    def __init__(self, base_url=None):
        self.base_url = (base_url or settings.DSA_API_URL).rstrip('/')
        self.timeout = getattr(settings, 'DSA_REQUEST_TIMEOUT', 12)
        self.session = requests.Session()
        self.session.headers.update({'Accept': 'application/json', 'User-Agent': 'StockReview-DSA-Bridge/1.0'})

    def _request(self, method, path, **kwargs):
        try:
            response = self.session.request(
                method,
                f'{self.base_url}{path}',
                timeout=kwargs.pop('timeout', self.timeout),
                **kwargs,
            )
            response.raise_for_status()
            if not response.content:
                return {}
            return response.json()
        except requests.RequestException as exc:
            detail = ''
            response = getattr(exc, 'response', None)
            if response is not None:
                try:
                    detail = response.json()
                except ValueError:
                    detail = response.text[:300]
            raise DSAClientError(f'DSA接口请求失败：{detail or exc}') from exc
        except ValueError as exc:
            raise DSAClientError('DSA接口返回了无法解析的JSON数据。') from exc

    def health(self):
        return self._request('GET', '/api/health', timeout=5)

    def start_analysis(self, stock_code):
        # 只发送官方文档明确支持的最小字段，降低上游版本变动造成的不兼容。
        return self._request(
            'POST',
            '/api/v1/analysis/analyze',
            json={'stock_code': stock_code, 'async_mode': True},
            timeout=20,
        )

    def get_task_status(self, task_id):
        return self._request('GET', f'/api/v1/analysis/status/{task_id}', timeout=20)

    def get_history(self, stock_code, page=1, limit=5):
        return self._request(
            'GET',
            '/api/v1/history',
            params={'stock_code': stock_code, 'page': page, 'limit': limit},
            timeout=20,
        )

    def get_history_detail(self, record_id):
        return self._request('GET', f'/api/v1/history/{record_id}', timeout=20)
