# backend/test_db.py

import pyodbc
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'config.json')


def load_config():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"خطا در بارگذاری config: {e}")
    return None


def test_connection():
    config = load_config()
    if not config:
        print("❌ فایل config.json پیدا نشد!")
        return False

    db_config = config.get('database', {})

    # استخراج تنظیمات
    server = db_config.get('server', '')
    database = db_config.get('database', '')
    driver = db_config.get('driver', 'ODBC Driver 17 for SQL Server')
    trusted = db_config.get('trusted_connection', False)
    user = db_config.get('user', '')
    password = db_config.get('password', '')

    # ساخت رشته اتصال
    if trusted:
        conn_str = f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};Trusted_Connection=yes;"
    else:
        conn_str = f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};UID={user};PWD={password};"

    print(f"🔌 تلاش برای اتصال به: {server}/{database}")
    print(f"📋 رشته اتصال: {conn_str}")

    try:
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM [Drug].[dbo].[FacHeder]")
        count = cursor.fetchone()[0]
        print(f"✅ اتصال برقرار شد! تعداد فاکتورها: {count}")
        conn.close()
        return True
    except Exception as e:
        print(f"❌ خطا در اتصال: {e}")
        return False


if __name__ == '__main__':
    test_connection()