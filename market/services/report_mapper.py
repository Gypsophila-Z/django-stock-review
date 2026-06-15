import json
import re
from decimal import Decimal, InvalidOperation
from uuid import uuid4


def _walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def find_first(payload, keys, default=None):
    key_set = set(keys)
    for node in _walk(payload):
        for key in keys:
            if key in node and node[key] not in (None, '', [], {}):
                return node[key]
        for key, value in node.items():
            if str(key).lower() in key_set and value not in (None, '', [], {}):
                return value
    return default


def extract_task_id(payload):
    task_id = find_first(payload, ['task_id', 'id'])
    if task_id:
        return str(task_id)
    accepted = find_first(payload, ['accepted'], [])
    if isinstance(accepted, list) and accepted:
        item = accepted[0]
        if isinstance(item, dict):
            return str(item.get('task_id') or item.get('id') or '')
    return ''


def normalize_status(value):
    value = str(value or '').lower()
    if value in {'completed', 'complete', 'success', 'succeeded', 'done'}:
        return 'completed'
    if value in {'failed', 'failure', 'error', 'cancelled', 'canceled'}:
        return 'failed'
    if value in {'processing', 'running', 'in_progress', 'working'}:
        return 'processing'
    return 'pending'


def normalize_progress(value):
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0
    if 0 < number <= 1:
        number *= 100
    return max(0, min(100, int(round(number))))


def to_decimal(value):
    if value in (None, ''):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value)).quantize(Decimal('0.01'))
        except InvalidOperation:
            return None
    match = re.search(r'-?\d+(?:\.\d+)?', str(value).replace(',', ''))
    if not match:
        return None
    try:
        return Decimal(match.group()).quantize(Decimal('0.01'))
    except InvalidOperation:
        return None


def to_int(value, default=None):
    if value in (None, ''):
        return default
    match = re.search(r'-?\d+(?:\.\d+)?', str(value))
    if not match:
        return default
    return int(round(float(match.group())))


def as_text(value):
    if value in (None, ''):
        return ''
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def as_list(value):
    if value in (None, ''):
        return []
    if isinstance(value, list):
        result = []
        for item in value:
            if isinstance(item, dict):
                text = item.get('title') or item.get('description') or item.get('content') or item.get('text')
                result.append(as_text(text or item))
            else:
                result.append(as_text(item))
        return [item for item in result if item]
    if isinstance(value, dict):
        return [f'{key}：{as_text(val)}' for key, val in value.items() if val not in (None, '')]
    text = as_text(value)
    parts = re.split(r'[\n；;]+|(?=\d+[\.、])', text)
    cleaned = [re.sub(r'^\s*[-•\d\.、]+\s*', '', item).strip() for item in parts]
    return [item for item in cleaned if item]


def extract_report_payload(status_payload):
    for key in ('report', 'result', 'analysis_result', 'report_data'):
        value = find_first(status_payload, [key])
        if isinstance(value, dict):
            return value
    return status_payload if isinstance(status_payload, dict) else {}


def extract_history_items(payload):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ('items', 'records', 'history', 'data', 'results'):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = extract_history_items(value)
            if nested:
                return nested
    return []


def map_report(payload, stock, source='dsa'):
    payload = payload if isinstance(payload, dict) else {}
    score = to_int(find_first(payload, ['sentiment_score', 'ai_score', 'overall_score', 'score']), 68)
    score = max(0, min(100, score if score is not None else 68))

    return {
        'query_id': as_text(find_first(payload, ['query_id', 'record_id', 'report_id'])) or f'{source}-{stock.code}-{uuid4().hex}',
        'source': source,
        'score': score,
        'sentiment_label': as_text(find_first(payload, ['sentiment_label', 'sentiment', 'market_sentiment'])),
        'trend_prediction': as_text(find_first(payload, ['trend_prediction', 'trend', 'trend_label'])) or '中性',
        'operation_advice': as_text(find_first(payload, ['operation_advice', 'advice', 'recommendation', 'strategy_advice'])) or '等待更多信号确认。',
        'action': as_text(find_first(payload, ['action', 'operation', 'decision'])) or '观察',
        'analysis_summary': as_text(find_first(payload, ['analysis_summary', 'core_conclusion', 'summary', 'conclusion', 'brief'])) or '报告已生成，请结合风险点与交易纪律综合判断。',
        'risk_points': as_list(find_first(payload, ['risk_alerts', 'risk_points', 'risk_factors', 'risks', 'risk_warning'])),
        'catalysts': as_list(find_first(payload, ['catalysts', 'positive_catalysts', 'opportunities', 'bullish_factors'])),
        'ideal_buy': as_text(find_first(payload, ['ideal_buy', 'ideal_buy_price', 'buy_price'])),
        'secondary_buy': as_text(find_first(payload, ['secondary_buy', 'secondary_buy_price'])),
        'stop_loss': as_text(find_first(payload, ['stop_loss', 'stop_loss_price'])),
        'take_profit': as_text(find_first(payload, ['take_profit', 'take_profit_price', 'target_price'])),
        'current_price': to_decimal(find_first(payload, ['current_price', 'latest_price', 'price'])),
        'change_pct': to_decimal(find_first(payload, ['change_pct', 'change_percent', 'pct_change'])),
        'model_used': as_text(find_first(payload, ['model_used', 'llm_model', 'model'])),
        'data_quality_score': to_int(find_first(payload, ['data_quality_score', 'quality_score', 'completeness_score'])),
        'news_summary': as_text(find_first(payload, ['news_summary', 'news_content', 'latest_news', 'news_analysis'])),
        'financial_summary': as_text(find_first(payload, ['financial_summary', 'financial_report', 'fundamental_analysis', 'fundamentals'])),
        'report_markdown': as_text(find_first(payload, ['report_markdown', 'markdown_report', 'markdown', 'full_report'])),
        'raw_report': payload,
    }
