#!/usr/bin/env python3
# check_env.py - 环境诊断脚本
import sys
import os
import subprocess
import importlib.util

print("=" * 60)
print("StockReview Pro 环境诊断工具")
print("=" * 60)

errors = []
warnings = []

# 1. Python版本
print("\n[1/9] Python版本")
py_ver = sys.version_info
print(f"   当前: {sys.version}")
if py_ver < (3, 9):
    errors.append("Python版本过低，需要 >= 3.9")
else:
    print("   ✅ 通过")

# 2. 关键依赖
print("\n[2/9] 核心依赖检查")
deps = {
    'django': 'Django',
    'PIL': 'Pillow',
    'akshare': 'AkShare',
    'requests': 'requests',
    'dotenv': 'python-dotenv',
}
for mod, name in deps.items():
    spec = importlib.util.find_spec(mod)
    if spec:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, '__version__', getattr(m, 'VERSION', 'unknown'))
            print(f"   ✅ {name}: {ver}")
        except Exception as e:
            warnings.append(f"{name} 已安装但导入异常: {e}")
            print(f"   ⚠️ {name}: 导入异常")
    else:
        errors.append(f"缺少依赖: {name} (pip install {name})")
        print(f"   ❌ {name}: 未安装")

# 3. Django项目结构
print("\n[3/9] Django项目结构")
required_files = [
    'manage.py',
    'stockreview/settings.py',
    'stockreview/urls.py',
    'market/models.py',
    'market/views.py',
    'market/urls.py',
]
for f in required_files:
    if os.path.exists(f):
        print(f"   ✅ {f}")
    else:
        errors.append(f"缺少关键文件: {f}")

# 4. 数据库
print("\n[4/9] 数据库状态")
db_path = 'db.sqlite3'
if os.path.exists(db_path):
    size = os.path.getsize(db_path)
    print(f"   ✅ db.sqlite3 存在 ({size/1024:.1f} KB)")
    # 检查表
    try:
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'stockreview.settings')
        django.setup()
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [t[0] for t in cursor.fetchall()]
            market_tables = [t for t in tables if 'market' in t or 'auth' in t or 'django' in t]
            print(f"   ✅ 数据库表: {len(market_tables)} 个相关表")
            if len(market_tables) < 5:
                warnings.append("数据库表数量偏少，可能未执行 migrate")
    except Exception as e:
        warnings.append(f"数据库检查异常: {e}")
        print(f"   ⚠️ 无法读取数据库: {e}")
else:
    errors.append("缺少 db.sqlite3，请运行: python manage.py migrate")

# 5. 静态文件目录
print("\n[5/9] 静态文件/媒体目录")
dirs_to_check = ['static', 'media', 'media/review_img', 'templates']
for d in dirs_to_check:
    if os.path.exists(d):
        print(f"   ✅ {d}/")
    else:
        warnings.append(f"目录不存在: {d}/ (运行时会自动创建或需要手动创建)")
        print(f"   ⚠️ {d}/ 不存在")

# 6. 数据脚本
print("\n[6/9] 演示数据脚本")
if os.path.exists('scripts/import_demo_data.py'):
    print("   ✅ scripts/import_demo_data.py")
else:
    warnings.append("缺少数据导入脚本")

# 7. DSA环境变量（可选）
print("\n[7/9] DSA连接配置 (可选)")
dsa_enabled = os.environ.get('DSA_ENABLED', 'false').lower() == 'true'
dsa_url = os.environ.get('DSA_API_URL', 'http://127.0.0.1:8001')
if dsa_enabled:
    print(f"   ℹ️ DSA已启用: {dsa_url}")
    import urllib.request
    try:
        req = urllib.request.Request(f"{dsa_url}/docs", method='HEAD')
        req.add_header('User-Agent', 'Mozilla/5.0')
        with urllib.request.urlopen(req, timeout=3) as resp:
            print("   ✅ DSA服务可连接")
    except Exception as e:
        warnings.append(f"DSA服务连接失败: {e}")
        print(f"   ⚠️ DSA服务连接失败 (离线模式可用)")
else:
    print(f"   ℹ️ DSA未启用，将使用离线演示模式")
    print(f"   ℹ️ 如需启用: export DSA_ENABLED=true")

# 8. 端口占用
print("\n[8/9] 端口检查")
import socket
for port in [8000, 8001]:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', port))
        print(f"   ✅ 端口 {port} 可用")
    except socket.error:
        print(f"   ⚠️ 端口 {port} 已被占用")
    finally:
        s.close()

# 9. 编译测试
print("\n[9/9] Python语法检查")
py_files = []
for root, dirs, files in os.walk('.'):
    if 'venv' in root or '__pycache__' in root or '.git' in root:
        continue
    for f in files:
        if f.endswith('.py'):
            py_files.append(os.path.join(root, f))

fail_compile = 0
for f in py_files[:20]:  # 只检查前20个，避免太慢
    try:
        import py_compile
        py_compile.compile(f, doraise=True)
    except Exception as e:
        fail_compile += 1
        if fail_compile <= 3:
            warnings.append(f"语法错误: {f} - {e}")

if fail_compile == 0:
    print(f"   ✅ 已检查 {min(len(py_files),20)} 个文件，无语法错误")
else:
    warnings.append(f"共 {fail_compile} 个文件存在语法错误")

# 总结
print("\n" + "=" * 60)
print("诊断结果")
print("=" * 60)
if errors:
    print(f"\n❌ 严重错误 ({len(errors)}项，必须修复):")
    for e in errors:
        print(f"   - {e}")
if warnings:
    print(f"\n⚠️ 警告 ({len(warnings)}项，可能影响功能):")
    for w in warnings:
        print(f"   - {w}")

if not errors and not warnings:
    print("\n🎉 环境完美，可以直接运行！")
    print("\n启动命令:")
    print("   python manage.py runserver")
elif not errors:
    print("\n✅ 核心环境就绪，警告项不影响基础运行")
    print("\n启动命令:")
    print("   python manage.py runserver")
else:
    print("\n❌ 请先修复错误，再运行项目")
    print("\n快速修复:")
    print("   pip install -r requirements.txt")
    print("   python manage.py migrate")
    print("   python scripts/import_demo_data.py")