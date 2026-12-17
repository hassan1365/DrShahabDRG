# backend/app.py
# -*- coding: utf-8 -*-

import os
import sys
import logging
from flask import Flask, request, send_from_directory, jsonify, render_template_string
from flask_cors import CORS
import json
import traceback
from config import Config

# ============================================================
# مسیرها
# ============================================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, 'backend')
FRONTEND_DIR = os.path.join(BASE_DIR, 'frontend')
FONTS_DIR = os.path.join(BASE_DIR, 'fonts')
# Canonical config path is owned by backend.database; this local value is only for display.
CONFIG_FILE = os.path.join(BASE_DIR, 'db_config.json')

# ============================================================
# تنظیم لاگ
# ============================================================

LOG_FILE = os.path.join(BASE_DIR, 'server_error.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
    ]
)
logger = logging.getLogger(__name__)

# ============================================================
# ایجاد Flask App
# ============================================================

app = Flask(__name__)
CORS(app)

# جلوگیری از کش شدن Frontend/API در اجرای لوکال؛ هر بار نسخه واقعی فایل‌ها خوانده شود.
@app.after_request
def disable_local_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

logger.info("=" * 60)
logger.info("🚀 شروع راه‌اندازی سیستم داروخانه")
logger.info(f"📂 FRONTEND_DIR: {FRONTEND_DIR}")
logger.info(f"📂 BASE_DIR: {BASE_DIR}")
logger.info("=" * 60)


# ============================================================
# مسیرهای اصلی
# ============================================================

@app.route('/')
def index():
    """صفحه اصلی - سرویس index.html از پوشه frontend"""
    try:
        index_path = os.path.join(FRONTEND_DIR, 'index.html')
        logger.info(f"📄 جستجوی index.html در: {index_path}")

        if os.path.exists(index_path):
            logger.info("✅ index.html پیدا شد")
            return send_from_directory(FRONTEND_DIR, 'index.html')
        else:
            logger.warning(f"⚠️ index.html پیدا نشد در: {index_path}")
            return '''
            <!DOCTYPE html>
            <html lang="fa" dir="rtl">
            <head>
                <meta charset="UTF-8">
                <title>سیستم داروخانه</title>
                <style>
                    body { font-family: Tahoma; background: #667eea; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
                    .box { background: white; padding: 50px; border-radius: 20px; text-align: center; max-width: 600px; }
                    h1 { color: #2d3748; }
                    .status { color: #48bb78; font-size: 18px; }
                    .links { margin: 20px 0; }
                    .links a { display: inline-block; margin: 5px 10px; color: #667eea; text-decoration: none; padding: 10px 20px; border: 1px solid #667eea; border-radius: 8px; }
                    .links a:hover { background: #667eea; color: white; }
                </style>
            </head>
            <body>
                <div class="box">
                    <h1>💊 سیستم داروخانه</h1>
                    <p class="status">✅ سیستم فعال است</p>
                    <div class="links">
                        <a href="/api/reports/test">🧪 تست API</a>
                        <a href="/api/reports/advanced">📊 گزارشات</a>
                        <a href="/api/reports/invoices">📋 فاکتورها</a>
                    </div>
                    <p style="color: #a0aec0; font-size: 12px;">نسخه 1.0.45 | Flask</p>
                </div>
            </body>
            </html>
            '''
    except Exception as e:
        logger.error(f"❌ خطا: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/frontend/<path:path>')
def serve_frontend(path):
    """سرویس فایل‌های استاتیک فرانت‌اند"""
    try:
        return send_from_directory(FRONTEND_DIR, path)
    except Exception as e:
        logger.error(f"❌ خطا در سرویس {path}: {e}")
        return jsonify({'error': 'File not found'}), 404


@app.route('/fonts/<path:path>')
def serve_fonts(path):
    """سرویس فونت‌ها"""
    try:
        return send_from_directory(FONTS_DIR, path)
    except Exception as e:
        logger.error(f"❌ خطا در سرویس فونت {path}: {e}")
        return jsonify({'error': 'Font not found'}), 404


# ============================================================
# API های تست
# ============================================================

@app.route('/api/reports/test', methods=['GET'])
def test_route():
    """تست API"""
    return jsonify({
        'success': True,
        'message': '✅ reports_bp کار می‌کند!'
    })


@app.route('/api/reports/ping', methods=['GET'])
def ping():
    """تست اتصال"""
    return jsonify({
        'success': True,
        'message': 'pong',
        'timestamp': str(__import__('datetime').datetime.now())
    })


# ============================================================
# ✅ ثبت Blueprintها (اصلاح شده - با name متفاوت)
# ============================================================

def register_blueprints():
    """
    ثبت همه‌ی Blueprintهای موجود در routes/

    برای سازگاری با فرانت‌اند، reports_bp در دو مسیر ثبت می‌شود:
    1. /api (برای مسیرهای جدید مثل /api/advanced)
    2. /api/reports (برای مسیرهای قدیمی مثل /api/reports/advanced)

    برای جلوگیری از خطای 'name already registered'،
    در ثبت دوم از name='reports_v2' استفاده می‌شود.
    """

    # ============================================================
    # ثبت reports_bp در دو مسیر (با نام‌های متفاوت)
    # ============================================================
    try:
        from routes.reports import reports_bp

        # ✅ مسیر ۱: با پیشوند /api (مسیرهای جدید)
        app.register_blueprint(reports_bp, url_prefix='/api')
        logger.info("✅ reports_bp ثبت شد با مسیر /api (برای مسیرهای جدید)")

        # ✅ مسیر ۲: با پیشوند /api/reports (مسیرهای قدیمی)
        # ⚠️ استفاده از name='reports_v2' برای جلوگیری از تداخل نام
        app.register_blueprint(reports_bp, url_prefix='/api/reports', name='reports_v2')
        logger.info("✅ reports_bp ثبت شد با مسیر /api/reports (با نام reports_v2)")

    except ImportError as e:
        logger.warning(f"⚠️ خطا در import reports_bp: {e}", exc_info=True)
    except Exception as e:
        logger.error(f"❌ خطا در ثبت reports_bp: {e}", exc_info=True)

    # ============================================================
    # ثبت سایر Blueprintها
    # ============================================================

    blueprint_modules = [
        ('routes.payments', 'payments_bp', {}),
        ('routes.drugs', 'drugs_bp', {}),
        ('routes.kheyrie', 'kheyrie_bp', {}),
        ('routes.invoices', 'invoices_bp', {}),
        ('routes.buy', 'buy_bp', {}),
        ('routes.insurance', 'insurance_bp', {}),
        ('routes.returns', 'returns_bp', {}),
        ('routes.users', 'users_bp', {}),
        ('routes.product_analysis', 'product_analysis_bp', {}),
        ('routes.patients', 'patients_bp', {}),
        ('routes.shift_report', 'shift_report_bp', {}),
    ]

    for module_name, bp_name, kwargs in blueprint_modules:
        try:
            module = __import__(module_name, fromlist=[bp_name])
            blueprint = getattr(module, bp_name)
            app.register_blueprint(blueprint, **kwargs)
            logger.info(f"✅ {bp_name} ثبت شد")
            BLUEPRINT_STATUS[bp_name] = {"ok": True, "error": None}
        except ImportError as e:
            logger.warning(f"⚠️ خطا در import {bp_name}: {e}", exc_info=True)
            BLUEPRINT_STATUS[bp_name] = {"ok": False, "error": f"ImportError: {e}"}
        except Exception as e:
            logger.error(f"❌ خطا در ثبت {bp_name}: {e}", exc_info=True)
            BLUEPRINT_STATUS[bp_name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}


BLUEPRINT_STATUS = {}
register_blueprints()


# ============================================================
# ✅ تهیه‌ی UpdateManager برای مدیریت آپدیت‌ها
# ============================================================

try:
    from update_manager import UpdateManager
    from routes.updates import updates_bp, set_update_manager
    
    # ایجاد نمونه‌ی UpdateManager
    update_manager = UpdateManager(BASE_DIR)
    set_update_manager(update_manager)
    
    # ثبت routes آپدیت
    app.register_blueprint(updates_bp)
    logger.info("✅ updates_bp ثبت شد (سیستم آپدیت فعال)")
    logger.info(f"📦 نسخه‌ی فعلی: {update_manager.get_current_version()}")
except ImportError as e:
    logger.warning(f"⚠️ خطا در import UpdateManager: {e}")
except Exception as e:
    logger.error(f"❌ خطا در تهیه‌ی UpdateManager: {e}", exc_info=True)


@app.route('/api/_health/blueprints', methods=['GET'])
def blueprint_health():
    """وضعیت ثبت هر Blueprint - برای عیب‌یابی سریع خطاهای 404."""
    return jsonify({
        'success': True,
        'blueprints': BLUEPRINT_STATUS,
    })


# ============================================================
# ✅ نوشتن وضعیت Blueprintها در یک فایل کنار برنامه، همان لحظه‌ی استارت
# (بدون نیاز به باز کردن مرورگر یا کنسول - فقط خود فایل را باز کنید)
# ============================================================
try:
    status_path = os.path.join(BASE_DIR, 'blueprint_status.json')
    with open(status_path, 'w', encoding='utf-8') as f:
        json.dump(BLUEPRINT_STATUS, f, ensure_ascii=False, indent=2)
    logger.info(f"📝 وضعیت Blueprintها در {status_path} نوشته شد")
except Exception as e:
    logger.error(f"❌ نوشتن blueprint_status.json ناموفق بود: {e}")


# ============================================================
# ✅ هندلر خطای سراسری برای مسیرهای /api/*
# بدون این، وقتی یک route پیدا نمی‌شود یا کرش می‌کند، Flask یک صفحه‌ی
# HTML برمی‌گرداند و فرانت‌اند وقتی روی آن res.json() صدا می‌زند خطای
# "Unexpected token '<'" می‌دهد. این هندلرها همیشه JSON برمی‌گردانند.
# ============================================================

@app.errorhandler(404)
def handle_404(e):
    if request.path.startswith('/api/'):
        return jsonify({
            'success': False,
            'message': f'مسیر {request.path} پیدا نشد. برای بررسی علت، فایل blueprint_status.json کنار برنامه را ببینید.',
        }), 404
    return e


@app.errorhandler(500)
def handle_500(e):
    logger.error(f"❌ خطای داخلی سرور در {request.path}: {e}", exc_info=True)
    if request.path.startswith('/api/'):
        return jsonify({
            'success': False,
            'message': f'خطای داخلی سرور: {e}',
        }), 500
    return e



# ============================================================
# تنظیمات اجرای برنامه / منوی قابل فعال‌سازی از config
# ============================================================
@app.route('/api/app/config', methods=['GET'])
def get_app_config():
    try:
        from database import load_full_config
        root = load_full_config()
        app_cfg = root.get('app', {}) or {}
        server_cfg = root.get('server', {}) or {}
        return jsonify({
            'success': True,
            'version': app_cfg.get('version', '1.0.50'),
            'app_name': app_cfg.get('app_name', 'داروخانه شهاب'),
            'menu': root.get('menu', {}) or {},
            'reorder': root.get('reorder', {}) or {},
            'server': {
                'host': server_cfg.get('host', '0.0.0.0'),
                'port': int(server_cfg.get('port', 5010))
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================
# تنظیمات دیتابیس (db_config.json)
# ============================================================

@app.route('/api/db/config', methods=['GET'])
def get_db_config():
    """خواندن تنظیمات فعلی دیتابیس از db_config.json"""
    try:
        from database import load_db_config

        config = load_db_config()

        # پسورد را برای امنیت کامل برنمی‌گردانیم
        safe_config = dict(config)
        if safe_config.get('password'):
            safe_config['password'] = ''

        return jsonify({
            'success': True,
            'config': safe_config,
            'config_file': CONFIG_FILE
        })
    except Exception as e:
        logger.error(f"❌ خطا در خواندن تنظیمات دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/db/config', methods=['POST'])
def save_db_config_route():
    """ذخیره‌ی تنظیمات جدید دیتابیس در db_config.json"""
    try:
        from database import load_db_config, save_db_config, reload_connections_from_file

        data = request.get_json(force=True) or {}

        config = load_db_config()

        for key in ('server', 'database', 'username', 'driver'):
            if data.get(key):
                config[key] = data[key]

        if data.get('password'):
            config['password'] = data['password']

        if 'trusted_connection' in data:
            config['trusted_connection'] = (
                'yes' if data['trusted_connection'] else 'no'
            )

        ok = save_db_config(config)

        if ok:
            reload_connections_from_file()
            return jsonify({
                'success': True,
                'message': '✅ تنظیمات ذخیره شد',
                'config_file': CONFIG_FILE
            })
        else:
            return jsonify({
                'success': False,
                'message': '❌ خطا در ذخیره‌ی تنظیمات'
            }), 500

    except Exception as e:
        logger.error(f"❌ خطا در ذخیره‌ی تنظیمات دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/db/test', methods=['GET'])
def test_db_route():
    """تست اتصال به دیتابیس با تنظیمات فعلی"""
    try:
        from database import load_db_config, test_connection

        config = load_db_config()
        success, message = test_connection()

        safe_config = dict(config)
        if safe_config.get('password'):
            safe_config['password'] = ''

        return jsonify({
            'success': success,
            'message': message,
            'config': safe_config,
            'config_file': CONFIG_FILE
        }), (200 if success else 500)

    except Exception as e:
        logger.error(f"❌ خطا در تست اتصال دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


# ============================================================
# مسیرهای دیباگ
# ============================================================

@app.route('/debug/info', methods=['GET'])
def debug_info():
    """اطلاعات دیباگ"""
    frontend_exists = os.path.exists(FRONTEND_DIR)
    index_exists = os.path.exists(os.path.join(FRONTEND_DIR, 'index.html'))
    frontend_files = os.listdir(FRONTEND_DIR) if frontend_exists else []

    return jsonify({
        'base_dir': BASE_DIR,
        'backend_dir': BACKEND_DIR,
        'frontend_dir': FRONTEND_DIR,
        'frontend_exists': frontend_exists,
        'index_exists': index_exists,
        'index_path': os.path.join(FRONTEND_DIR, 'index.html'),
        'frontend_files': frontend_files,
        'routes': [str(rule) for rule in app.url_map.iter_rules()],
        'config_file': CONFIG_FILE,
        'config_exists': os.path.exists(CONFIG_FILE)
    })


# ============================================================
# اجرا
# ============================================================

if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("🚀 اجرای مستقیم app.py")
    logger.info(f"📍 http://127.0.0.1:5003")
    logger.info("=" * 60)
    app.run(host=Config.SERVER_HOST, port=Config.SERVER_PORT, debug=False)