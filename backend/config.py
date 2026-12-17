import os
import json
import logging
from database import CONFIG_FILE, load_full_config, load_db_config

logger = logging.getLogger(__name__)
CONFIG = load_full_config()
DB = load_db_config()

class Config:
    DB_SERVER = DB['server']
    DB_NAME = DB['database']
    DB_USER = DB['username']
    DB_PASSWORD = DB['password']
    DB_TRUSTED = DB['trusted_connection']
    DB_DRIVER = DB['driver']
    CRM_DB_NAME = CONFIG['crm_database']

    SERVER_HOST = CONFIG.get('server', {}).get('host', '0.0.0.0')
    SERVER_PORT = CONFIG.get('server', {}).get('port', 5007)
    SERVER_DEBUG = CONFIG.get('server', {}).get('debug', False)
    FAC_STATE = CONFIG.get('app', {}).get('fac_state', '1')
    CART_COLS = CONFIG.get('app', {}).get('cart_cols', 2)
    CART_ROWS = CONFIG.get('app', {}).get('cart_rows', 5)
    APP_NAME = CONFIG.get('app', {}).get('app_name', 'داروخانه شهاب')
    APP_VERSION = CONFIG.get('app', {}).get('version', '1.0.48')
    MENU = CONFIG.get('menu', {})
    REORDER = CONFIG.get('reorder', {})
    LOG_DB = CONFIG.get('app', {}).get('log_db', 'ShahabDRG')
    CARD_ROW_HEIGHT = CONFIG.get('app', {}).get('card_row_height', 70)
    FRONTEND_PATH = CONFIG.get('frontend', {}).get('path', '../frontend/index.html')

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False

    @staticmethod
    def database_uri():
        from database import get_connection_string
        return get_connection_string(DB)

SQLALCHEMY_DATABASE_URI = Config.database_uri()
