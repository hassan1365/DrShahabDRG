# backend/routes/db.py
# -*- coding: utf-8 -*-

from flask import Blueprint, request, jsonify
from database import SessionLocal
import logging
import traceback

logger = logging.getLogger(__name__)

# ─── ایجاد Blueprint ───
db_bp = Blueprint('db', __name__, url_prefix='/api/db')


# ─── مسیرها ───

@db_bp.route('/config', methods=['GET'])
def get_db_config():
    """دریافت تنظیمات دیتابیس"""
    try:
        from flask import current_app
        config = current_app.config.get('DB_CONFIG', {})

        # حذف اطلاعات حساس
        safe_config = {
            'server': config.get('server', ''),
            'database': config.get('database', ''),
            'driver': config.get('driver', ''),
            'connected': False
        }

        # تست اتصال
        try:
            session = SessionLocal()
            session.execute("SELECT 1")
            session.close()
            safe_config['connected'] = True
        except Exception as e:
            safe_config['connected'] = False
            safe_config['error'] = str(e)

        return jsonify({
            'success': True,
            'data': safe_config
        })
    except Exception as e:
        logger.error(f"❌ خطا در دریافت تنظیمات دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@db_bp.route('/test', methods=['GET'])
def test_db_connection():
    """تست اتصال به دیتابیس"""
    try:
        session = SessionLocal()
        result = session.execute("SELECT 1 AS test")
        row = result.fetchone()
        session.close()

        return jsonify({
            'success': True,
            'message': '✅ اتصال به دیتابیس برقرار است',
            'data': {'test': row.test if row else None}
        })
    except Exception as e:
        logger.error(f"❌ خطا در تست دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': f'❌ خطا در اتصال به دیتابیس: {str(e)}'
        }), 500


@db_bp.route('/tables', methods=['GET'])
def get_tables():
    """دریافت لیست جداول دیتابیس"""
    try:
        session = SessionLocal()
        result = session.execute("""
            SELECT 
                TABLE_NAME,
                TABLE_TYPE
            FROM 
                INFORMATION_SCHEMA.TABLES
            WHERE 
                TABLE_TYPE = 'BASE TABLE'
            ORDER BY 
                TABLE_NAME
        """)
        tables = [{'name': row.TABLE_NAME, 'type': row.TABLE_TYPE} for row in result.fetchall()]
        session.close()

        return jsonify({
            'success': True,
            'data': tables,
            'count': len(tables)
        })
    except Exception as e:
        logger.error(f"❌ خطا در دریافت لیست جداول: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@db_bp.route('/info', methods=['GET'])
def get_db_info():
    """دریافت اطلاعات کامل دیتابیس"""
    try:
        session = SessionLocal()

        # نسخه SQL Server
        version_result = session.execute("SELECT @@VERSION AS version")
        version = version_result.fetchone().version

        # تعداد جداول
        tables_result = session.execute("""
            SELECT COUNT(*) AS count 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_TYPE = 'BASE TABLE'
        """)
        table_count = tables_result.fetchone().count

        # نام دیتابیس فعلی
        db_result = session.execute("SELECT DB_NAME() AS db_name")
        db_name = db_result.fetchone().db_name

        session.close()

        return jsonify({
            'success': True,
            'data': {
                'database_name': db_name,
                'version': version.split(',')[0] if version else 'Unknown',
                'table_count': table_count,
                'connected': True
            }
        })
    except Exception as e:
        logger.error(f"❌ خطا در دریافت اطلاعات دیتابیس: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@db_bp.route('/query', methods=['POST'])
def execute_query():
    """اجرای کوئری دلخواه (فقط SELECT)"""
    try:
        data = request.get_json()
        query = data.get('query', '').strip()

        if not query:
            return jsonify({
                'success': False,
                'message': 'کوئری خالی است'
            }), 400

        # فقط SELECT مجاز است
        if not query.upper().startswith('SELECT'):
            return jsonify({
                'success': False,
                'message': 'فقط کوئری‌های SELECT مجاز هستند'
            }), 400

        session = SessionLocal()
        result = session.execute(query)

        # تبدیل نتیجه به لیست
        columns = result.keys()
        rows = []
        for row in result.fetchall():
            row_dict = {}
            for idx, col in enumerate(columns):
                row_dict[col] = row[idx]
            rows.append(row_dict)

        session.close()

        return jsonify({
            'success': True,
            'data': rows,
            'count': len(rows),
            'columns': list(columns)
        })
    except Exception as e:
        logger.error(f"❌ خطا در اجرای کوئری: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500