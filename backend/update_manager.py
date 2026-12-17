# -*- coding: utf-8 -*-
"""
Update Manager for ShahabDRG
نظام به‌روزرسانی خودکار برنامه — سازگار با GitHub Releases (مخزن خصوصی)
"""

import os
import sys
import json
import shutil
import zipfile
import requests
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Tuple, List, Optional

logger = logging.getLogger(__name__)


class UpdateManager:
    """مدیریت به‌روزرسانی برنامه از GitHub Releases"""

    def __init__(self, base_dir: str, update_server: str = None):
        self.base_dir = Path(base_dir)
        self.backend_dir = self.base_dir / 'backend'
        self.frontend_dir = self.base_dir / 'frontend'
        self.update_cache_dir = self.base_dir / '.update_cache'
        self.backup_dir = self.base_dir / '.backups'
        self.update_manifest_file = self.base_dir / 'update_manifest.json'

        # آدرس API گیت‌هاب (مخزن خصوصی hassan1365/DrShahabDRG)
        self.update_server = update_server or \
            'https://api.github.com/repos/hassan1365/DrShahabDRG/releases/latest'

        self.update_cache_dir.mkdir(exist_ok=True)
        self.backup_dir.mkdir(exist_ok=True)

    # ------------------------------------------------------------------
    # توکن گیت‌هاب و هدرها
    # ------------------------------------------------------------------
    def _load_github_token(self) -> str:
        """خواندن توکن از db_config.json (بخش github.token)"""
        config_file = self.base_dir / 'db_config.json'
        try:
            with open(config_file, 'r', encoding='utf-8-sig') as f:
                config = json.load(f)
            return config.get('github', {}).get('token', '')
        except Exception as e:
            logger.warning(f'نمی‌توانم توکن گیت‌هاب را بخوانم: {e}')
            return ''

    def _github_headers(self) -> Dict[str, str]:
        headers = {'Accept': 'application/vnd.github+json'}
        token = self._load_github_token()
        if token:
            headers['Authorization'] = f'Bearer {token}'
        return headers

    # ------------------------------------------------------------------
    # نسخه
    # ------------------------------------------------------------------
    def get_current_version(self) -> str:
        """دریافت نسخه‌ی فعلی از db_config.json"""
        config_file = self.base_dir / 'db_config.json'
        try:
            with open(config_file, 'r', encoding='utf-8-sig') as f:
                config = json.load(f)
            return config.get('app', {}).get('version', '1.0.0')
        except Exception as e:
            logger.warning(f'نمی‌توانم نسخه را بخوانم: {e}')
            return '1.0.0'

    def set_version(self, version: str):
        """نوشتن نسخه‌ی جدید در db_config.json"""
        config_file = self.base_dir / 'db_config.json'
        try:
            with open(config_file, 'r', encoding='utf-8-sig') as f:
                config = json.load(f)
            config.setdefault('app', {})
            config['app']['version'] = version
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            logger.info(f'✅ نسخه به‌روز شد: {version}')
        except Exception as e:
            logger.error(f'خطا در نوشتن نسخه: {e}')

    def compare_versions(self, v1: str, v2: str) -> int:
        """
        مقایسه دو نسخه:
        -1: v1 < v2 (نسخه جدیدتر موجود است)
         0: v1 == v2
         1: v1 > v2
        """
        try:
            v1_parts = [int(x) for x in v1.split('.')]
            v2_parts = [int(x) for x in v2.split('.')]
            while len(v1_parts) < len(v2_parts):
                v1_parts.append(0)
            while len(v2_parts) < len(v1_parts):
                v2_parts.append(0)

            if v1_parts < v2_parts:
                return -1
            elif v1_parts > v2_parts:
                return 1
            else:
                return 0
        except Exception as e:
            logger.warning(f'خطا در مقایسه نسخه: {e}')
            return 0

    # ------------------------------------------------------------------
    # بررسی به‌روزرسانی از GitHub Releases
    # ------------------------------------------------------------------
    def check_for_updates(self) -> Optional[Dict]:
        """
        چک کردن نسخه‌ی جدید از آخرین Release گیت‌هاب
        """
        try:
            current = self.get_current_version()

            response = requests.get(
                self.update_server,
                headers=self._github_headers(),
                timeout=10
            )

            # اگر هنوز هیچ Release ساخته نشده باشد، گیت‌هاب 404 می‌دهد
            if response.status_code == 404:
                logger.info('هنوز هیچ Release‌ای در مخزن گیت‌هاب ساخته نشده است')
                return {
                    'has_update': False,
                    'current_version': current,
                    'new_version': None,
                    'changelog': '',
                    'download_url': '',
                    'size_mb': 0
                }

            response.raise_for_status()
            data = response.json()

            latest_tag = (data.get('tag_name') or '').lstrip('v')
            if not latest_tag:
                return {
                    'has_update': False,
                    'current_version': current,
                    'new_version': None,
                    'changelog': '',
                    'download_url': '',
                    'size_mb': 0
                }

            assets = data.get('assets', [])
            zip_asset = next(
                (a for a in assets if a.get('name', '').endswith('.zip')),
                None
            )

            download_url = zip_asset['browser_download_url'] if zip_asset else ''
            size_mb = (zip_asset['size'] / (1024 * 1024)) if zip_asset else 0

            cmp = self.compare_versions(current, latest_tag)

            return {
                'has_update': cmp < 0,
                'current_version': current,
                'new_version': latest_tag,
                'changelog': data.get('body', ''),
                'download_url': download_url,
                'size_mb': round(size_mb, 2)
            }

        except Exception as e:
            logger.error(f'خطا در چک کردن آپدیت: {e}')
            return None

    # ------------------------------------------------------------------
    # دانلود
    # ------------------------------------------------------------------
    def download_update(self, download_url: str, progress_callback=None) -> Optional[Path]:
        """
        دانلود فایل آپدیت از گیت‌هاب
        هدر Authorization هم اضافه می‌شود چون مخزن خصوصی است.
        """
        try:
            cache_file = self.update_cache_dir / 'update.zip'

            logger.info(f'⬇️ شروع دانلود از: {download_url}')
            response = requests.get(
                download_url,
                headers=self._github_headers(),
                stream=True,
                timeout=60
            )
            response.raise_for_status()

            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            chunk_size = 1024 * 1024  # 1 MB

            with open(cache_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_callback:
                            progress_callback(downloaded, total_size)

            logger.info(f'✅ آپدیت دانلود شد: {cache_file}')
            return cache_file
        except Exception as e:
            logger.error(f'خطا در دانلود آپدیت: {e}')
            return None

    # ------------------------------------------------------------------
    # بکاپ
    # ------------------------------------------------------------------
    def create_backup(self, version: str) -> Optional[Path]:
        """ایجاد بکاپ از نسخه‌ی فعلی قبل از آپدیت"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f'backup_{version}_{timestamp}.zip'
            backup_path = self.backup_dir / backup_name

            logger.info(f'🔄 در حال ایجاد بکاپ: {backup_path}')

            with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                # بکاپ backend
                if self.backend_dir.exists():
                    for root, dirs, files in os.walk(self.backend_dir):
                        # پوشه‌های cache و __pycache__ را رد کن
                        dirs[:] = [d for d in dirs if d not in ('__pycache__', '.pytest_cache')]
                        for file in files:
                            if file.endswith(('.pyc', '.log')):
                                continue
                            file_path = Path(root) / file
                            arcname = file_path.relative_to(self.base_dir)
                            zf.write(file_path, arcname)

                # بکاپ frontend (اگر وجود دارد)
                if self.frontend_dir.exists():
                    for root, dirs, files in os.walk(self.frontend_dir):
                        for file in files:
                            if file.endswith(('.log',)):
                                continue
                            file_path = Path(root) / file
                            arcname = file_path.relative_to(self.base_dir)
                            zf.write(file_path, arcname)

            logger.info('✅ بکاپ ایجاد شد')
            return backup_path
        except Exception as e:
            logger.error(f'خطا در ایجاد بکاپ: {e}')
            return None

    # ------------------------------------------------------------------
    # اعمال آپدیت
    # ------------------------------------------------------------------
    def apply_update(self, update_zip: Path, new_version: str) -> Tuple[bool, str]:
        """اعمال آپدیت (جایگزینی فایل‌ها)"""
        try:
            current_version = self.get_current_version()
            backup = self.create_backup(current_version)
            if not backup:
                return False, 'نمی‌توانستم بکاپ بگیرم'

            logger.info('🔄 در حال اعمال آپدیت...')

            with zipfile.ZipFile(update_zip, 'r') as zf:
                for file_info in zf.infolist():
                    file_path = self.base_dir / file_info.filename

                    # امنیت: جلوگیری از path traversal
                    try:
                        file_path.resolve().relative_to(self.base_dir.resolve())
                    except ValueError:
                        logger.warning(f'مسیر نامعتبر نادیده گرفته شد: {file_info.filename}')
                        continue

                    file_path.parent.mkdir(parents=True, exist_ok=True)

                    if not file_info.filename.endswith('/'):
                        with zf.open(file_info) as source, open(file_path, 'wb') as target:
                            target.write(source.read())
                        logger.debug(f'  ✓ {file_info.filename}')

            self.set_version(new_version)
            self._record_update(current_version, new_version, backup)

            logger.info(f'✅ آپدیت موفق: {current_version} → {new_version}')
            return True, f'آپدیت موفق: {new_version}'
        except Exception as e:
            logger.error(f'خطا در اعمال آپدیت: {e}')
            return False, f'خطا: {str(e)}'

    # ------------------------------------------------------------------
    # بازگشت
    # ------------------------------------------------------------------
    def rollback(self, backup_path: Optional[Path] = None) -> Tuple[bool, str]:
        """بازگشت به نسخه‌ی قبلی"""
        try:
            if not backup_path:
                backups = sorted(self.backup_dir.glob('backup_*.zip'), reverse=True)
                if not backups:
                    return False, 'بکاپی برای بازگشت موجود نیست'
                backup_path = backups[0]

            if not backup_path.exists():
                return False, f'بکاپ پیدا نشد: {backup_path}'

            logger.info(f'🔄 در حال بازگشت از بکاپ: {backup_path}')

            with zipfile.ZipFile(backup_path, 'r') as zf:
                for file_info in zf.infolist():
                    file_path = self.base_dir / file_info.filename

                    try:
                        file_path.resolve().relative_to(self.base_dir.resolve())
                    except ValueError:
                        continue

                    file_path.parent.mkdir(parents=True, exist_ok=True)

                    if not file_info.filename.endswith('/'):
                        with zf.open(file_info) as source, open(file_path, 'wb') as target:
                            target.write(source.read())

            # خواندن نسخه از نام بکاپ: backup_1.0.48_20231215_120000.zip
            backup_name = backup_path.stem
            parts = backup_name.split('_')
            if len(parts) >= 2:
                # بخش دوم نام، نسخه است (ممکن است شامل نقطه باشد)
                version = parts[1]
                self.set_version(version)

            logger.info('✅ بازگشت موفق')
            return True, 'برنامه به نسخه‌ی قبلی بازگردانده شد'
        except Exception as e:
            logger.error(f'خطا در بازگشت: {e}')
            return False, f'خطا: {str(e)}'

    # ------------------------------------------------------------------
    # manifest / history
    # ------------------------------------------------------------------
    def _record_update(self, old_version: str, new_version: str, backup_path: Path):
        """ثبت سابقه‌ی آپدیت در manifest"""
        try:
            manifest = {}
            if self.update_manifest_file.exists():
                with open(self.update_manifest_file, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)

            if 'history' not in manifest:
                manifest['history'] = []

            manifest['history'].append({
                'timestamp': datetime.now().isoformat(),
                'from_version': old_version,
                'to_version': new_version,
                'backup': str(backup_path.name)
            })

            if len(manifest['history']) > 10:
                manifest['history'] = manifest['history'][-10:]

            with open(self.update_manifest_file, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f'نمی‌توانم manifest را ثبت کنم: {e}')

    def get_update_history(self) -> List[Dict]:
        """دریافت سابقه‌ی آپدیت‌ها"""
        try:
            if self.update_manifest_file.exists():
                with open(self.update_manifest_file, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                return manifest.get('history', [])
            return []
        except Exception as e:
            logger.warning(f'نمی‌توانم سابقه را بخوانم: {e}')
            return []

    def cleanup_old_backups(self, keep_count: int = 5):
        """پاک کردن بکاپ‌های قدیمی"""
        try:
            backups = sorted(self.backup_dir.glob('backup_*.zip'), reverse=True)
            if len(backups) > keep_count:
                for old_backup in backups[keep_count:]:
                    old_backup.unlink()
                    logger.info(f'بکاپ قدیمی پاک شد: {old_backup.name}')
        except Exception as e:
            logger.warning(f'خطا در پاک کردن بکاپ‌های قدیمی: {e}')