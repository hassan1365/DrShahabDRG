import json
import pyodbc
import os
import sys


# پیدا کردن مسیر درست پوشه data
def get_data_path():
    if getattr(sys, 'frozen', False):
        # حالت EXE
        return os.path.join(os.path.dirname(sys.executable), 'data')
    else:
        # حالت توسعه - مسیر backend رو پیدا کن
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # اگه توی backend هستیم، بریم یک پله بالا
        parent_dir = os.path.dirname(current_dir)
        data_path = os.path.join(parent_dir, 'backend', 'data')
        if os.path.exists(data_path):
            return data_path
        # اگه نه، توی همون پوشه فعلی بگرد
        return os.path.join(current_dir, 'data')


data_path = get_data_path()
config_file = os.path.join(data_path, 'config.json')

print(f"🔍 Searching for config at: {config_file}")

if not os.path.exists(config_file):
    print("❌ config.json not found!")
    print(f"📁 Please create: {config_file}")
    sys.exit(1)

with open(config_file, 'r', encoding='utf-8') as f:
    config = json.load(f)

db_config = config['database']

if db_config.get('trusted_connection', False):
    conn_str = (
        f"DRIVER={{{db_config['driver']}}};"
        f"SERVER={db_config['server']};"
        f"DATABASE={db_config['database']};"
        f"Trusted_Connection=yes;"
    )
else:
    conn_str = (
        f"DRIVER={{{db_config['driver']}}};"
        f"SERVER={db_config['server']};"
        f"DATABASE={db_config['database']};"
        f"UID={db_config['user']};"
        f"PWD={db_config['password']};"
    )

print(f"🔌 Connecting with: {db_config.get('user', 'Windows Auth')}")
print(f"📊 Server: {db_config['server']}")
print(f"📊 Database: {db_config['database']}")

try:
    conn = pyodbc.connect(conn_str)
    print("✅ اتصال برقرار شد!")

    # تست کوئری
    cursor = conn.cursor()
    cursor.execute("SELECT @@VERSION as version")
    row = cursor.fetchone()
    print(f"📊 SQL Version: {row.version[:60]}...")

    conn.close()
except Exception as e:
    print(f"❌ خطا: {e}")