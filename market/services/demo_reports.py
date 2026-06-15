from copy import deepcopy


DEMO_REPORTS = {
    '600519': {
        'score': 42,
        'sentiment_label': '谨慎',
        'trend_prediction': '震荡偏弱',
        'operation_advice': '监管风险未解除前以观察为主，避免追涨。',
        'action': '观望',
        'analysis_summary': '品牌与现金流仍具韧性，但监管问询提高了短期不确定性，需等待公司回复及业绩预期重新稳定。',
        'risk_points': ['监管问询可能引发估值折价', '业绩增速放缓后机构预期仍需修正', '高估值消费资产对资金面变化较敏感'],
        'catalysts': ['监管回复消除核心疑虑', '渠道库存和批价企稳', '中长期分红能力保持稳定'],
        'ideal_buy': '1420.00', 'secondary_buy': '1380.00', 'stop_loss': '1360.00', 'take_profit': '1550.00',
        'current_price': '1468.00', 'change_pct': '-1.28', 'model_used': 'DSA Demo Engine', 'data_quality_score': 78,
        'news_summary': '演示数据：近期关注监管问询、渠道库存与核心产品批价变化。',
        'financial_summary': '演示数据：盈利质量仍较高，但增长斜率和估值匹配度需要持续观察。',
    },
    '300750': {
        'score': 86,
        'sentiment_label': '积极',
        'trend_prediction': '震荡偏强',
        'operation_advice': '趋势保持良好，可持有并以关键均线作为风控参考。',
        'action': '持有',
        'analysis_summary': '箱体突破后量价结构改善，产业链地位与现金流质量较强，但仍需防范海外政策和锂电价格竞争。',
        'risk_points': ['海外贸易政策扰动', '行业价格竞争压缩利润率', '短期突破后存在回踩确认需求'],
        'catalysts': ['储能需求继续增长', '海外客户拓展', '新技术路线量产'],
        'ideal_buy': '201.00', 'secondary_buy': '195.00', 'stop_loss': '188.00', 'take_profit': '225.00',
        'current_price': '206.50', 'change_pct': '2.35', 'model_used': 'DSA Demo Engine', 'data_quality_score': 88,
        'news_summary': '演示数据：储能与动力电池需求维持景气，市场关注海外政策及新技术量产节奏。',
        'financial_summary': '演示数据：规模优势突出，现金流与研发投入较强，利润率仍受行业竞争影响。',
    },
    '601111': {
        'score': 63,
        'sentiment_label': '中性',
        'trend_prediction': '震荡',
        'operation_advice': '原油价格高位时控制仓位，等待成本压力缓和。',
        'action': '谨慎持有',
        'analysis_summary': '客运需求恢复带来收入支撑，但WTI原油突破85美元后燃油成本压力上升，短期盈利弹性受限。',
        'risk_points': ['油价上涨推高燃油成本', '汇率波动影响外币负债', '需求恢复不及预期'],
        'catalysts': ['国际航线继续恢复', '油价回落', '票价与客座率改善'],
        'ideal_buy': '7.05', 'secondary_buy': '6.80', 'stop_loss': '6.55', 'take_profit': '8.10',
        'current_price': '7.32', 'change_pct': '-0.68', 'model_used': 'DSA Demo Engine', 'data_quality_score': 76,
        'news_summary': '演示数据：国际航线修复与暑运需求偏正面，但油价上行构成主要逆风。',
        'financial_summary': '演示数据：收入处于修复阶段，成本端对油价和汇率高度敏感。',
    },
    '600547': {
        'score': 88,
        'sentiment_label': '积极',
        'trend_prediction': '看多',
        'operation_advice': '趋势向上但接近压力区，适合持有并等待回踩，不宜盲目追高。',
        'action': '持有',
        'analysis_summary': '金价突破前高带动黄金板块盈利预期上修，山东黄金量价配合良好，仍需关注美元和实际利率反向波动。',
        'risk_points': ['金价高位波动加大', '美元指数反弹可能压制贵金属', '短线获利盘集中'],
        'catalysts': ['降息预期升温', '避险需求上升', '黄金产量和成本改善'],
        'ideal_buy': '28.10', 'secondary_buy': '27.50', 'stop_loss': '26.90', 'take_profit': '30.50',
        'current_price': '28.60', 'change_pct': '1.06', 'model_used': 'DSA Demo Engine', 'data_quality_score': 91,
        'news_summary': '演示数据：降息预期与避险需求支持黄金，市场关注金价突破后的持续性。',
        'financial_summary': '演示数据：黄金价格上行改善盈利弹性，产量、成本和资源储量是核心跟踪指标。',
    },
    '000001': {
        'score': 57,
        'sentiment_label': '偏谨慎',
        'trend_prediction': '震荡偏弱',
        'operation_advice': '主力资金连续流出，等待资金面企稳后再评估。',
        'action': '减仓观察',
        'analysis_summary': '估值处于相对低位，但主力资金连续流出，银行板块仍受净息差和资产质量预期约束。',
        'risk_points': ['主力资金连续净流出', '净息差继续承压', '房地产相关资产质量风险'],
        'catalysts': ['存款成本改善', '资产质量优于预期', '高股息风格回归'],
        'ideal_buy': '10.80', 'secondary_buy': '10.40', 'stop_loss': '10.10', 'take_profit': '12.20',
        'current_price': '11.25', 'change_pct': '-0.44', 'model_used': 'DSA Demo Engine', 'data_quality_score': 74,
        'news_summary': '演示数据：银行板块关注资金流、净息差与房地产风险化解进展。',
        'financial_summary': '演示数据：估值较低，但盈利改善需要负债成本与资产质量共同支撑。',
    },
}


def get_demo_report(stock):
    data = deepcopy(DEMO_REPORTS.get(stock.code, {}))
    if not data:
        data = {
            'score': 68,
            'sentiment_label': '中性',
            'trend_prediction': '震荡',
            'operation_advice': '等待更多数据确认后再制定交易计划。',
            'action': '观察',
            'analysis_summary': f'{stock.name}当前缺少实时DSA数据，页面展示离线演示分析。',
            'risk_points': ['实时数据源尚未连接', '报告仅用于课程演示'],
            'catalysts': ['启动DSA服务后可生成真实报告'],
            'model_used': 'DSA Demo Engine',
            'data_quality_score': 60,
        }
    data['stock_code'] = stock.code
    data['stock_name'] = stock.name
    data['source'] = 'demo'
    return data
