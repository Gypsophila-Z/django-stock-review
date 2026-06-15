# StockReview Pro · DSA 集成版

一个面向期末展示的股票期货复盘网站。主系统使用 **Django 4.2 + SQLite + Bootstrap 5 + ECharts**，并通过REST API连接开源项目 **Daily Stock Analysis（DSA）**，获得真实行情聚合、新闻检索和大模型分析能力。

> 本项目仅供课程学习与研究，不构成投资建议。

## 一、整合后的核心功能

- A股行情、黄金/白银/原油/纳斯达克跨市场监测
- 风险警报中心、持仓每日体检、K线图和复盘笔记
- DSA一键深度排雷：AI评分、趋势、操作建议、风险点、利好催化
- 理想买入价、第二买入价、止损价、止盈价
- 新闻与基本面摘要、模型名称、数据质量评分
- AI任务中心：等待中、分析中、已完成、失败和进度轮询
- 报告历史保存，完整原始JSON留档
- DSA不可用时自动切换缓存或离线演示报告，保证答辩稳定
- 手机端Offcanvas导航、动态菜单激活、A股红涨绿跌配色
- Django后台管理

## 二、项目架构

```text
浏览器
  ↓
StockReview Django（默认 127.0.0.1:8000）
  ├─ 用户、持仓、复盘、风险和页面展示
  ├─ SQLite保存AI任务与AI报告
  └─ REST API桥接
          ↓
Daily Stock Analysis FastAPI（建议 127.0.0.1:8001）
  ├─ 多数据源行情
  ├─ 新闻和公告搜索
  └─ LLM分析报告
```

两个项目使用独立Python环境。StockReview不会复制DSA的前端，也不会把DSA的大量依赖装进Django环境。

## 三、直接运行离线演示版

压缩包已经包含迁移后的SQLite数据库和演示报告。

```bash
pip install -r requirements.txt
python manage.py runserver
```

访问：

- 首页：`http://127.0.0.1:8000/`
- 后台：`http://127.0.0.1:8000/admin/`
- 登录：`http://127.0.0.1:8000/accounts/login/`
- AI任务中心：`http://127.0.0.1:8000/analysis/tasks/`

演示账号：

```text
用户名：admin
密码：admin123
```

离线模式下，点击股票详情页的“开始深度排雷”，系统会立即生成与股票行业相匹配的演示报告。

## 四、启用真实DSA分析

### 1. 单独安装Daily Stock Analysis

在另一个目录和虚拟环境中操作：

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git
cd daily_stock_analysis
python -m venv venv
```

Windows：

```bash
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

macOS / Linux：

```bash
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

编辑DSA自己的 `.env`，至少配置一个可用的大模型API Key。新闻搜索服务属于推荐配置，不配置时报告新闻质量可能下降。

### 2. 在8001端口启动DSA FastAPI

```bash
python main.py --serve-only --host 127.0.0.1 --port 8001
```

DSA Swagger接口文档：

```text
http://127.0.0.1:8001/docs
```

### 3. 启动StockReview真实模式

另开一个终端，进入本项目目录。

Windows CMD：

```bat
set DSA_ENABLED=true
set DSA_API_URL=http://127.0.0.1:8001
python manage.py runserver 8000
```

Windows PowerShell：

```powershell
$env:DSA_ENABLED="true"
$env:DSA_API_URL="http://127.0.0.1:8001"
python manage.py runserver 8000
```

macOS / Linux：

```bash
export DSA_ENABLED=true
export DSA_API_URL=http://127.0.0.1:8001
python manage.py runserver 8000
```

### 4. 检查连接

```bash
python manage.py check_dsa
```

连接成功后，页面顶部会显示“DSA在线模式”。

## 五、环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DSA_ENABLED` | `false` | 是否向外部DSA服务提交真实任务 |
| `DSA_API_URL` | `http://127.0.0.1:8001` | DSA FastAPI地址 |
| `DSA_REQUEST_TIMEOUT` | `12` | 普通HTTP请求超时秒数 |
| `DSA_DEMO_FALLBACK_ENABLED` | `true` | DSA异常时是否回退缓存/演示报告 |

本项目附带 `.env.example` 作为配置说明。Django默认不会自动读取该文件，演示时可直接使用上面的系统环境变量命令。

## 六、数据库与演示数据

首次从空数据库运行：

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python scripts/import_demo_data.py
```

重新执行数据导入脚本不会重复创建同一批股票、行情、风险、持仓、笔记和演示AI报告。

## 七、AI分析流程

1. 用户进入股票详情页并点击“开始深度排雷”。
2. Django向DSA的 `/api/v1/analysis/analyze` 提交股票代码。
3. Django保存DSA返回的 `task_id`。
4. 页面每2秒请求Django任务状态接口。
5. Django查询DSA的 `/api/v1/analysis/status/{task_id}`。
6. 任务完成后，Django优先读取状态结果；必要时再读取DSA历史报告。
7. 报告映射到 `AIAnalysisReport`，同时保留上游完整JSON。
8. 首页和股票详情页自动使用最新报告。

服务器端也可以手动同步未完成任务：

```bash
python manage.py sync_dsa_tasks
```

## 八、关键新增文件

```text
market/
├── context_processors.py
├── services/
│   ├── analysis_service.py
│   ├── demo_reports.py
│   ├── dsa_client.py
│   └── report_mapper.py
├── management/commands/
│   ├── check_dsa.py
│   └── sync_dsa_tasks.py
├── templates/market/
│   ├── _sidebar_nav.html
│   └── analysis_tasks.html
└── migrations/
    └── 0002_aianalysistask_aianalysisreport.py
```

## 九、测试与检查

```bash
python manage.py check
python manage.py test market
python -m compileall market stockreview scripts
```

## 十、原始课程项目命令汇总

```bash
django-admin startproject stockreview
cd stockreview
python manage.py startapp market
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python scripts/import_demo_data.py
python manage.py runserver
```

## 十一、开源项目说明

本项目通过HTTP API与以下开源项目集成：

- `ZhuLinsen/daily_stock_analysis`
- License：MIT
- 本压缩包不包含DSA完整源码及其依赖，真实模式需要单独安装并启动DSA服务。

详见 `THIRD_PARTY_NOTICES.md`。
