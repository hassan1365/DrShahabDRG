# -*- coding: utf-8 -*-
"""ShahabDRG launcher.

در حالت EXE، کد Python برنامه عمداً از پوشه backend کنار EXE بارگذاری می‌شود.
بنابراین اصلاح route/query های Python بدون Build مجدد EXE ممکن است.
"""
import os
import sys
import webbrowser
import threading
import time
import logging
import importlib


if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BACKEND_DIR = os.path.join(BASE_DIR, 'backend')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)




def ensure_dependencies():
    """Ensure backend Python dependencies exist before importing Flask/app."""
    required = [
        ('flask', 'Flask'),
        ('flask_cors', 'Flask-Cors'),
        ('sqlalchemy', 'SQLAlchemy'),
        ('pyodbc', 'pyodbc'),
        ('jdatetime', 'jdatetime'),
        ('openpyxl', 'openpyxl'),
    ]
    missing=[]
    for mod, pkg in required:
        try:
            importlib.import_module(mod)
        except Exception:
            missing.append(pkg)
    if not missing:
        return
    req = os.path.join(BASE_DIR, 'backend', 'requirements.txt')
    logger.warning('⚠️ Python dependencies missing: %s', ', '.join(missing))
    if not os.path.isfile(req):
        raise RuntimeError(f'backend/requirements.txt پیدا نشد: {req}')
    import subprocess
    logger.info('📦 در حال نصب وابستگی‌های برنامه از %s ...', req)
    cmd=[sys.executable, '-m', 'pip', 'install', '-r', req]
    result=subprocess.run(cmd, cwd=BASE_DIR)
    if result.returncode != 0:
        raise RuntimeError('نصب وابستگی‌ها ناموفق بود. اینترنت و pip را بررسی کنید.')
    # Verify Flask explicitly before continuing.
    importlib.import_module('flask')
    logger.info('✅ وابستگی‌های Python آماده هستند.')


def load_external_app():
    """Load backend/app.py from the folder beside the EXE/source project."""
    app_file = os.path.join(BACKEND_DIR, 'app.py')
    if not os.path.isfile(app_file):
        raise FileNotFoundError(
            f"backend/app.py پیدا نشد. مسیر مورد انتظار: {app_file}"
        )

    # backend must be first so routes/models/database are loaded externally.
    if BACKEND_DIR not in sys.path:
        sys.path.insert(0, BACKEND_DIR)
    else:
        sys.path.remove(BACKEND_DIR)
        sys.path.insert(0, BACKEND_DIR)

    # Remove a previously imported app module so a restarted launcher cannot
    # accidentally keep a bundled copy in memory.
    for _name in list(sys.modules):
        if _name == 'app' or _name == 'routes' or _name.startswith('routes.') or _name.startswith('models.') or _name.startswith('services.'):
            sys.modules.pop(_name, None)
    module = importlib.import_module('app')
    return module.app


def run_server():
    try:
        os.chdir(BASE_DIR)
        logger.info("🚀 در حال راه‌اندازی ShahabDRG...")
        logger.info(f"📁 BASE_DIR: {BASE_DIR}")
        logger.info(f"📁 BACKEND_DIR: {BACKEND_DIR}")
        config_file = os.path.join(BASE_DIR, 'db_config.json')
        logger.info(f"🔐 DB CONFIG FILE (ONLY SOURCE): {config_file}")
        if not os.path.isfile(config_file):
            raise FileNotFoundError(f'db_config.json پیدا نشد: {config_file}')

        ensure_dependencies()
        app = load_external_app()
        import json
        with open(config_file, 'r', encoding='utf-8-sig') as f:
            runtime_cfg = json.load(f)
        runtime_version = runtime_cfg.get('app', {}).get('version', '1.0.50')
        runtime_host = runtime_cfg.get('server', {}).get('host', '0.0.0.0')
        runtime_port = int(runtime_cfg.get('server', {}).get('port', 5010))

        logger.info(f"✅ سرور آماده است — V{runtime_version}")
        logger.info(f"📍 http://127.0.0.1:{runtime_port}")
        app.run(
            host=runtime_host,
            port=runtime_port,
            debug=False,
            use_reloader=False
        )
    except Exception as e:
        logger.exception(f"❌ خطا در راه‌اندازی: {e}")


def main():
    print()
    print("=" * 60)
    print("💊 ShahabDRG - سیستم داروخانه")
    print(f"📁 مسیر: {BASE_DIR}")
    print("=" * 60)
    print()

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    time.sleep(2)
    try:
        import json
        cfg_path = os.path.join(BASE_DIR, 'db_config.json')
        with open(cfg_path, 'r', encoding='utf-8-sig') as f:
            _cfg = json.load(f)
        _port = int(_cfg.get('server', {}).get('port', 5010))
        webbrowser.open(f'http://127.0.0.1:{_port}')
    except Exception:
        pass

    print("✅ سرور در حال اجراست: http://127.0.0.1:5007")
    print("📋 برای خروج Ctrl+C را بزنید")
    print("=" * 60)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 خروج...")
        sys.exit(0)


if __name__ == '__main__':
    main()
