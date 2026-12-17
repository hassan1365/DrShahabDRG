# -*- coding: utf-8 -*-
"""
Update API Routes
مسیرهای API برای مدیریت به‌روزرسانی (سازگار با GitHub Releases خصوصی)
"""

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger(__name__)

updates_bp = Blueprint('updates', __name__, url_prefix='/api/updates')

_update_manager = None


def set_update_manager(manager):
    """تنظیم UpdateManager برای استفاده در routes"""
    global _update_manager
    _update_manager = manager


@updates_bp.route('/check', methods=['GET'])
def check_for_updates():
    """چک کردن نسخه‌ی جدید (از GitHub Releases)"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        custom_server = request.args.get('server')
        if custom_server:
            _update_manager.update_server = custom_server

        result = _update_manager.check_for_updates()

        if result is None:
            return jsonify({
                'status': 'error',
                'message': 'نمی‌توانستم از سرور اطلاعات بگیرم'
            }), 500

        return jsonify({
            'status': 'ok',
            'has_update': result.get('has_update', False),
            'current_version': result.get('current_version', ''),
            'new_version': result.get('new_version'),
            'changelog': result.get('changelog', ''),
            'size_mb': result.get('size_mb', 0),
            # مهم: آدرس دانلود را هم برگردان تا فرانت‌اند بتواند به /download بفرستد
            'download_url': result.get('download_url', '')
        })
    except Exception as e:
        logger.error(f'خطا در چک کردن آپدیت: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500


@updates_bp.route('/download', methods=['POST'])
def download_update():
    """دانلود آپدیت"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        data = request.get_json() or {}
        download_url = data.get('download_url')
        new_version = data.get('version')

        if not download_url or not new_version:
            return jsonify({'error': 'download_url و version الزامی‌اند'}), 400

        logger.info(f'🔄 دانلود آپدیت: {new_version}')

        update_file = _update_manager.download_update(download_url)

        if not update_file:
            return jsonify({
                'status': 'error',
                'message': 'خطا در دانلود'
            }), 500

        return jsonify({
            'status': 'ok',
            'message': 'آپدیت دانلود شد',
            'version': new_version
        })
    except Exception as e:
        logger.error(f'خطا در دانلود: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500


@updates_bp.route('/apply', methods=['POST'])
def apply_update():
    """اعمال آپدیت"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        data = request.get_json() or {}
        new_version = data.get('version')

        if not new_version:
            return jsonify({'error': 'version الزامی است'}), 400

        update_zip = _update_manager.update_cache_dir / 'update.zip'

        if not update_zip.exists():
            return jsonify({
                'status': 'error',
                'message': 'آپدیت دانلود نشده‌است'
            }), 400

        logger.info(f'⚙️ اعمال آپدیت: {new_version}')
        success, message = _update_manager.apply_update(update_zip, new_version)

        if success:
            try:
                update_zip.unlink()
            except Exception:
                pass

            return jsonify({
                'status': 'ok',
                'message': message,
                'version': new_version,
                'requires_restart': True
            })
        else:
            return jsonify({
                'status': 'error',
                'message': message
            }), 500
    except Exception as e:
        logger.error(f'خطا در اعمال آپدیت: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500


@updates_bp.route('/rollback', methods=['POST'])
def rollback():
    """بازگشت به نسخه‌ی قبلی"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        data = request.get_json() or {}
        backup_name = data.get('backup')

        backup_path = None
        if backup_name:
            backup_path = _update_manager.backup_dir / backup_name

        logger.info('🔄 بازگشت به نسخه‌ی قبلی')
        success, message = _update_manager.rollback(backup_path)

        if success:
            return jsonify({
                'status': 'ok',
                'message': message,
                'requires_restart': True
            })
        else:
            return jsonify({
                'status': 'error',
                'message': message
            }), 500
    except Exception as e:
        logger.error(f'خطا در بازگشت: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500


@updates_bp.route('/history', methods=['GET'])
def get_history():
    """دریافت سابقه‌ی آپدیت‌ها"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        history = _update_manager.get_update_history()

        return jsonify({
            'status': 'ok',
            'history': history
        })
    except Exception as e:
        logger.error(f'خطا در دریافت سابقه: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500


@updates_bp.route('/version', methods=['GET'])
def get_version():
    """دریافت نسخه‌ی فعلی"""
    try:
        if not _update_manager:
            return jsonify({'error': 'UpdateManager تهیه نشده'}), 500

        version = _update_manager.get_current_version()

        return jsonify({
            'status': 'ok',
            'version': version
        })
    except Exception as e:
        logger.error(f'خطا در دریافت نسخه: {e}')
        return jsonify({'status': 'error', 'message': str(e)}), 500