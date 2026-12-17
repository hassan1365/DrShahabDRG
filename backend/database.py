import os
import sys
import json
import logging
import pyodbc
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

logger = logging.getLogger(__name__)

# SINGLE SOURCE OF TRUTH: only this external file is used for DB settings.
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONFIG_FILE = os.path.join(BASE_DIR, 'db_config.json')


def load_full_config():
    if not os.path.isfile(CONFIG_FILE):
        raise RuntimeError(f'فایل تنظیمات دیتابیس پیدا نشد: {CONFIG_FILE}')
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8-sig') as f:
            root = json.load(f)
        if not isinstance(root, dict):
            raise ValueError('ساختار db_config.json باید JSON object باشد')
        return root
    except Exception as e:
        raise RuntimeError(f'خطا در خواندن فایل تنظیمات {CONFIG_FILE}: {e}') from e


def load_db_config():
    root = load_full_config()
    raw = root.get('database')
    if not isinstance(raw, dict):
        raise RuntimeError(f'بخش database در {CONFIG_FILE} وجود ندارد یا معتبر نیست')
    required = ('server', 'database', 'username', 'password', 'driver', 'trusted_connection')
    missing = [k for k in required if k not in raw]
    if missing:
        raise RuntimeError(f'تنظیمات ناقص در {CONFIG_FILE}: {", ".join(missing)}')
    result = dict(raw)
    logger.info(
        f'✅ DB CONFIG ONLY FROM: {CONFIG_FILE} | server={result["server"]} | '
        f'database={result["database"]} | username={result["username"]} | '
        f'driver={result["driver"]} | trusted={result["trusted_connection"]}'
    )
    return result


def save_db_config(config):
    root = load_full_config()
    if not isinstance(config, dict):
        raise ValueError('تنظیمات دیتابیس باید object باشد')
    root['database'] = dict(config)
    if 'crm_database' not in root:
        raise RuntimeError(f'کلید crm_database در {CONFIG_FILE} وجود ندارد')
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(root, f, indent=4, ensure_ascii=False)
    logger.info(f'✅ DB CONFIG SAVED TO: {CONFIG_FILE}')
    return True


def update_db_config(server=None, database=None, username=None, password=None, driver=None, trusted=None):
    config = load_db_config()
    if server is not None: config['server'] = server
    if database is not None: config['database'] = database
    if username is not None: config['username'] = username
    if password is not None: config['password'] = password
    if driver is not None: config['driver'] = driver
    if trusted is not None: config['trusted_connection'] = 'yes' if trusted else 'no'
    return save_db_config(config)


def get_connection_string(config=None):
    """Build the exact ODBC connection string used by the standalone test_db.py.

    Important: the application connects through pyodbc.connect() with this exact
    string. SQLAlchemy is only used above it for sessions/queries; it does not
    build a different ODBC URL anymore.
    """
    config = config or load_db_config()
    required = ('driver', 'server', 'database', 'username', 'password', 'trusted_connection')
    missing = [k for k in required if config.get(k) is None]
    trusted = str(config.get('trusted_connection', '')).lower()
    if missing and not (set(missing).issubset({'username', 'password'}) and trusted in ('yes', 'true', '1')):
        raise RuntimeError(f'تنظیمات اتصال ناقص است ({", ".join(missing)})؛ فقط {CONFIG_FILE} منبع تنظیمات است')

    driver = str(config['driver']).strip()
    server = str(config['server']).strip().replace('\\\\', '\\')
    database = str(config['database']).strip()

    if trusted in ('yes', 'true', '1'):
        return (
            f'DRIVER={{{driver}}};'
            f'SERVER={server};'
            f'DATABASE={database};'
            'Trusted_Connection=yes;'
            'TrustServerCertificate=yes;'
            'Connection Timeout=10;'
        )

    username = str(config.get('username', ''))
    password = str(config.get('password', ''))
    return (
        f'DRIVER={{{driver}}};'
        f'SERVER={server};'
        f'DATABASE={database};'
        f'UID={username};'
        f'PWD={password};'
        'TrustServerCertificate=yes;'
        'Connection Timeout=10;'
    )


def _create_pyodbc_connection(config):
    """Open a connection exactly like the successful standalone test."""
    connection_string = get_connection_string(config)
    logger.info(
        '🔌 PYODBC CONNECT: server=%s | database=%s | user=%s | driver=%s',
        config.get('server'), config.get('database'), config.get('username'), config.get('driver')
    )
    return pyodbc.connect(connection_string)


def get_engine(config=None, database_override=None):
    """Create SQLAlchemy on top of the same pyodbc.connect() used by test_db.py."""
    cfg = dict(config or load_db_config())
    if database_override:
        cfg['database'] = database_override

    return create_engine(
        'mssql+pyodbc://',
        creator=lambda: _create_pyodbc_connection(cfg),
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=10,
        max_overflow=20,
        pool_timeout=30,
    )


def _build_engines_from_file():
    """Build the main engine and the CRM engine from db_config.json.

    Returns (engine, crm_engine, crm_db_name).
    """
    root = load_full_config()
    cfg = load_db_config()
    crm_db_name = root.get('crm_database')
    if not crm_db_name:
        raise RuntimeError(f'کلید crm_database در {CONFIG_FILE} وجود ندارد')
    main_engine = get_engine(cfg)
    crm_eng = get_engine(cfg, database_override=crm_db_name)
    return main_engine, crm_eng, crm_db_name


engine, crm_engine, CRM_DB_NAME = _build_engines_from_file()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def reload_connections_from_file():
    """Reload BOTH SQLAlchemy engines from the single external db_config.json."""
    global engine, crm_engine, CRM_DB_NAME, SessionLocal
    old_engine = engine
    old_crm = crm_engine
    engine, crm_engine, CRM_DB_NAME = _build_engines_from_file()
    SessionLocal.configure(bind=engine)
    try:
        old_engine.dispose()
        old_crm.dispose()
    except Exception:
        pass
    logger.info(f'✅ CONNECTIONS RELOADED ONLY FROM: {CONFIG_FILE}')
    return True

Base = declarative_base()


def get_connection():
    return engine.raw_connection()


def get_crm_connection():
    return crm_engine.raw_connection()


def test_connection():
    try:
        with engine.connect() as conn:
            row = conn.execute(text('SELECT 1 AS test')).fetchone()
            if row and row[0] == 1:
                return True, '✅ اتصال به دیتابیس موفق!'
    except Exception as e:
        logger.exception(f'❌ خطا در اتصال به دیتابیس: {e}')
        return False, f'❌ خطا در اتصال: {e}'
    return False, '❌ خطا در اتصال به دیتابیس'
