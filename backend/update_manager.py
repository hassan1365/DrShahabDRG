# -*- coding: utf-8 -*-
"""
Update Manager for ShahabDRG
نظام به‌روزرسانی خودکار برنامه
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
    """مدیریت به‌روزرسانی برنامه"""
    
    def __init__(self, base_dir: str, update_server: str = None):
        """
        base_dir: مسیر نصب برنامه (جایی که run.py و backend/ وجود دارد)
        update_server: آدرس سرور به‌روزرسانی (مثلاً https://updates.example.com)
        """
        self.base_dir = Path(base_dir)
        self.backend_dir = self.base_dir / 'backend'
        self.frontend_dir = self.base_dir / 'frontend'
        self.update_cache_dir = self.base_dir / '.update_cache'
        self.backup_dir = self.base_dir / '.backups'
        self.update_manifest_file = self.base_dir / 'update_manifest.json'
        
        # آدرس سرور (می‌شود تغییر داد یا از config خواند)
        self.update_server = update_server or 'https://updates.shahabdrg.local'
        
        # ایجاد فولدرهای مورد نیاز
        self.update_cache_dir.mkdir(exist_ok=True)
        self.backup_dir.mkdir(exist_ok=True)
    
    def get_current_version(self) -> str:
        """دریافت نسخه‌ی فعلی از db_config.json"""
        config_file = self.base_dir / 'db_config.json'
        try:
            with open(config_file, 'r', encoding='utf-8-sig') as f:
                config = json.load(f)
            return config.get('app', {}).get('version', '1.0.0')
        except Exception as e:
            logger.warning(f'نمی‌تونم نسخه را خواند: {e}')
            return '1.0.0'
    
    def set_version(self, version: str):
        """نوشتن نسخه‌ی جدید در db_config.json"""
        config_file = self.base_dir / 'db_config.json'
        try:
            with open(config_file, 'r', encoding='utf-8-sig') as f:
                config = json.load(f)
            config['app']['version'] = version
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            logger.info(f'✅ نسخه به‌روز شد: {version}')
        except Exception as e:
            logger.error(f'خطا در نوشتن نسخه: {e}')
    
    def compare_versions(self, v1: str, v2: str) -> int:
        """
        مقایسه دو نسخه
        -1: v1 < v2 (نسخه جدید تر موجود است)
         0: v1 == v2 (نسخه‌ها برابرند)
         1: v1 > v2 (نسخه فعلی جدید تر است)
        """
        try:
            v1_parts = [int(x) for x in v1.split('.')]
            v2_parts = [int(x) for x in v2.split('.')]
            
            # برابر کردن طول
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
    
    def check_for_updates(self) -> Optional[Dict]:
        """
        چک کردن نسخه‌ی جدید از سرور
        
        برمی‌گرداند:
        {
            'has_update': bool,
            'current_version': str,
            'new_version': str,
            'changelog': str,
            'download_url': str,
            'size_mb': float
        }
        """
        try:
            current = self.get_current_version()
            
            # درخواست اطلاعات نسخه از سرور
            check_url = f'{self.update_server}/api/check-updates'
            headers = {'X-Current-Version': current}
            
            response = requests.get(check_url, headers=headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            new_version = data.get('version')
            
            # مقایسه نسخه‌ها
            cmp = self.compare_versions(current, new_version)
            
            return {
                'has_update': cmp < 0,
                'current_version': current,
                'new_version': new_version,
                'changelog': data.get('changelog', ''),
                'download_url': data.get('download_url', ''),
                'size_mb': data.get('size_mb', 0),
                'files': data.get('files', [])  # لیست فایل‌های تغییر‌یافته
            }
        except Exception as e:
            logger.error(f'خطا در چک کردن آپدیت: {e}')
            return None
    
    def download_update(self, download_url: str, progress_callback=None) -> Optional[Path]:
        """
        دانلود فایل آپدیت
        progress_callback: تابعی برای نمایش پیشرفت (bytes_downloaded, total_bytes)
        """
        try:
            cache_file = self.update_cache_dir / 'update.zip'
            
            response = requests.get(download_url, stream=True, timeout=30)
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
    
    def create_backup(self, version: str) -> Optional[Path]:
        """
        ایجاد بکاپ از نسخه‌ی فعلی قبل از آپدیت
        """
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f'backup_{version}_{timestamp}.zip'
            backup_path = self.backup_dir / backup_name
            
            logger.info(f'🔄 در حال ایجاد بکاپ: {backup_path}')
            
            with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                # بکاپ backend
                for root, dirs, files in os.walk(self.backend_dir):
                    for file in files:
                        if file.endswith(('.pyc', '.log')):
                            continue
                        file_path = Path(root) / file
                        arcname = file_path.relative_to(self.base_dir)
                        zf.write(file_path, arcname)
                
                # بکاپ frontend
                for root, dirs, files in os.walk(self.frontend_dir):
                    for file in files:
                        if file.endswith(('.log',)):
                            continue
                        file_path = Path(root) / file
                        arcname = file_path.relative_to(self.base_dir)
                        zf.write(file_path, arcname)
            
            logger.info(f'✅ بکاپ ایجاد شد')
            return backup_path
        except Exception as e:
            logger.error(f'خطا در ایجاد بکاپ: {e}')
            return None
    
    def apply_update(self, update_zip: Path, new_version: str) -> Tuple[bool, str]:
        """
        اعمال آپدیت (جایگزینی فایل‌ها)
        
        برمی‌گرداند: (موفقیت, پیام)
        """
        try:
            # بکاپ قبل از آپدیت
            current_version = self.get_current_version()
            backup = self.create_backup(current_version)
            if not backup:
                return False, 'نمی‌توانستم بکاپ بگیرم'
            
            logger.info(f'🔄 در حال اعمال آپدیت...')
            
            # استخراج فایل‌های آپدیت
            with zipfile.ZipFile(update_zip, 'r') as zf:
                for file_info in zf.infolist():
                    file_path = self.base_dir / file_info.filename
                    
                    # مطمئن شویم فولدر والد وجود دارد
                    file_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # استخراج فایل
                    if not file_info.filename.endswith('/'):
                        with zf.open(file_info) as source, open(file_path, 'wb') as target:
                            target.write(source.read())
                        logger.debug(f'  ✓ {file_info.filename}')
            
            # به‌روز کردن نسخه
            self.set_version(new_version)
            
            # ثبت آپدیت در manifest
            self._record_update(current_version, new_version, backup)
            
            logger.info(f'✅ آپدیت موفق: {current_version} → {new_version}')
            return True, f'آپدیت موفق: {new_version}'
        except Exception as e:
            logger.error(f'خطا در اعمال آپدیت: {e}')
            return False, f'خطا: {str(e)}'
    
    def rollback(self, backup_path: Optional[Path] = None) -> Tuple[bool, str]:
        """
        بازگشت به نسخه‌ی قبلی
        اگر backup_path داده نشود، آخرین بکاپ استفاده می‌شود
        """
        try:
            # پیدا کردن آخرین بکاپ
            if not backup_path:
                backups = sorted(self.backup_dir.glob('backup_*.zip'), reverse=True)
                if not backups:
                    return False, 'بکاپی برای بازگشت موجود نیست'
                backup_path = backups[0]
            
            if not backup_path.exists():
                return False, f'بکاپ پیدا نشد: {backup_path}'
            
            logger.info(f'🔄 در حال بازگشت از بکاپ: {backup_path}')
            
            # استخراج بکاپ (جایگزین کردن فایل‌های فعلی)
            with zipfile.ZipFile(backup_path, 'r') as zf:
                for file_info in zf.infolist():
                    file_path = self.base_dir / file_info.filename
                    file_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    if not file_info.filename.endswith('/'):
                        with zf.open(file_info) as source, open(file_path, 'wb') as target:
                            target.write(source.read())
            
            # خواندن نسخه از نام بکاپ
            backup_name = backup_path.stem  # مثلاً: backup_1_0_48_20231215_120000
            parts = backup_name.split('_')
            if len(parts) >= 2:
                version = '_'.join(parts[1:4])  # دریافت نسخه (1_0_48)
                version = version.replace('_', '.')
                self.set_version(version)
            
            logger.info(f'✅ بازگشت موفق')
            return True, f'برنامه به نسخه‌ی قبلی بازگردانده شد'
        except Exception as e:
            logger.error(f'خطا در بازگشت: {e}')
            return False, f'خطا: {str(e)}'
    
    def _record_update(self, old_version: str, new_version: str, backup_path: Path):
        """ثبت‌کردن سابقه‌ی آپدیت در manifest"""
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
            
            # نگه‌داشتن فقط 10 آپدیت آخر
            if len(manifest['history']) > 10:
                manifest['history'] = manifest['history'][-10:]
            
            with open(self.update_manifest_file, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f'نمی‌توانستم manifest را ثبت‌کنم: {e}')
    
    def get_update_history(self) -> List[Dict]:
        """دریافت سابقه‌ی آپدیت‌ها"""
        try:
            if self.update_manifest_file.exists():
                with open(self.update_manifest_file, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                return manifest.get('history', [])
            return []
        except Exception as e:
            logger.warning(f'نمی‌توانستم سابقه را خواند: {e}')
            return []
    
    def cleanup_old_backups(self, keep_count: int = 5):
        """پاک کردن بکاپ‌های قدیمی (نگه‌داشتن آخرین N بکاپ)"""
        try:
            backups = sorted(self.backup_dir.glob('backup_*.zip'), reverse=True)
            if len(backups) > keep_count:
                for old_backup in backups[keep_count:]:
                    old_backup.unlink()
                    logger.info(f'بکاپ قدیمی پاک شد: {old_backup.name}')
        except Exception as e:
            logger.warning(f'خطا در پاک کردن بکاپ‌های قدیمی: {e}')
