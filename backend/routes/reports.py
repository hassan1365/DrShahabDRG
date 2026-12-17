# backend/routes/reports.py
# -*- coding: utf-8 -*-

from flask import Blueprint, request, jsonify, current_app
from database import SessionLocal

from models.fac_heder import FacHeder
from models.fac_radif import FacRadif
from models.kala import Kala
from models.sazeman import Sazeman
from models.users import Users
from models.sandogh import Sandogh
from models.kheyrie import Kheyrie
from models.posinfo import PosInfo
from models.poslog import PosLog

from datetime import datetime, timedelta, time

from sqlalchemy import (
    func,
    cast,
    Time,
    and_,
    or_,
    desc,
    text,
    exists,
    literal_column
)

import logging
import traceback

try:
    import jdatetime
except Exception:
    jdatetime = None


logger = logging.getLogger(__name__)


# ============================================================
# Blueprint
# ============================================================

reports_bp = Blueprint(
    'reports',
    __name__,
    url_prefix='/reports'
)


# ============================================================
# کش ساده (برای کاربران و بیمه‌ها)
# ============================================================

_USER_CACHE = {}
_INSURANCE_CACHE = {}


def get_cached_user(session, user_id):
    """دریافت کاربر با کش"""
    if not user_id:
        return None
    if user_id in _USER_CACHE:
        return _USER_CACHE[user_id]
    user = session.query(Users).filter(Users.Id == user_id).first()
    if user:
        _USER_CACHE[user_id] = user
    return user


def get_cached_insurance(session, code):
    """دریافت بیمه با کش"""
    if not code:
        return None
    if code in _INSURANCE_CACHE:
        return _INSURANCE_CACHE[code]
    ins = session.query(Sazeman).filter(Sazeman.CodeSazeMan == code).first()
    if ins:
        _INSURANCE_CACHE[code] = ins
    return ins


# ============================================================
# دیکشنری Kheyrie (تکمیلی)
# ============================================================

KHEYRIE_MAP = {
    1: {'name': 'تکمیلی دی 0% با حق فنی', 'type': 'insurance'},
    2: {'name': 'تکمیلی دی 10% با حق فنی', 'type': 'insurance'},
    3: {'name': 'تکمیلی دی 15% با حق فنی', 'type': 'insurance'},
    4: {'name': 'تکمیلی دی 20% با حق فنی', 'type': 'insurance'},
    5: {'name': 'تکمیلی دی 25% با حق فنی', 'type': 'insurance'},
    6: {'name': 'تکمیلی دی 30% با حق فنی', 'type': 'insurance'},
    7: {'name': 'تکمیلی دی 40% با حق فنی', 'type': 'insurance'},
    8: {'name': 'تکمیلی سینا 0%', 'type': 'insurance'},
    9: {'name': 'تکمیلی سینا 10%', 'type': 'insurance'},
    10: {'name': 'تکمیلی سینا 15%', 'type': 'insurance'},
    11: {'name': 'تکمیلی سینا 20%', 'type': 'insurance'},
    12: {'name': 'تکمیلی سینا 25%', 'type': 'insurance'},
    13: {'name': 'تکمیلی سینا 30%', 'type': 'insurance'},
    14: {'name': 'تکمیلی سینا 40%', 'type': 'insurance'},
    15: {'name': 'تکمیلی ایران 0% با حق فنی', 'type': 'insurance'},
    16: {'name': 'تکمیلی ایران 10% با حق فنی', 'type': 'insurance'},
    17: {'name': 'تکمیلی ایران 15% با حق فنی', 'type': 'insurance'},
    18: {'name': 'تکمیلی ایران 20% با حق فنی', 'type': 'insurance'},
    19: {'name': 'تکمیلی ایران 25% با حق فنی', 'type': 'insurance'},
    20: {'name': 'تکمیلی ایران 30% با حق فنی', 'type': 'insurance'},
    21: {'name': 'تکمیلی ایران 40% با حق فنی', 'type': 'insurance'},
    22: {'name': 'تکمیلی اس او اس 0%', 'type': 'insurance'},
    23: {'name': 'تکمیلی اس او اس 10%', 'type': 'insurance'},
    24: {'name': 'تکمیلی اس او اس 15%', 'type': 'insurance'},
    25: {'name': 'تکمیلی اس او اس 20%', 'type': 'insurance'},
    26: {'name': 'تکمیلی اس او اس 25%', 'type': 'insurance'},
    27: {'name': 'تکمیلی اس او اس 30%', 'type': 'insurance'},
    28: {'name': 'تکمیلی اس او اس 40%', 'type': 'insurance'},
    29: {'name': 'خرید پرسنلی', 'type': 'discount'},
    30: {'name': 'تخفیف بهداشتی', 'type': 'discount'},
    31: {'name': 'سهم صعب العلاج تامین اجتماعی', 'type': 'insurance'},
    32: {'name': 'تخفیف سایت', 'type': 'discount'},
    33: {'name': 'تخفیف نقدی سایت', 'type': 'discount'},
    34: {'name': 'حق فنی', 'type': 'fee'},
    35: {'name': 'تکمیلی دی 5% با حق فنی', 'type': 'insurance'},
    36: {'name': 'تکمیلی سینا 5%', 'type': 'insurance'},
    37: {'name': 'تکمیلی البرز 0%', 'type': 'insurance'},
    38: {'name': 'تکمیلی البرز 5%', 'type': 'insurance'},
    39: {'name': 'تکمیلی البرز 10%', 'type': 'insurance'},
    40: {'name': 'تکمیلی البرز 15%', 'type': 'insurance'},
    41: {'name': 'تکمیلی البرز 20%', 'type': 'insurance'},
    42: {'name': 'تکمیلی البرز 25%', 'type': 'insurance'},
    43: {'name': 'تکمیلی البرز 30%', 'type': 'insurance'},
    44: {'name': 'تکمیلی ایران 5% با حق فنی', 'type': 'insurance'},
    45: {'name': 'تکمیلی ملت 10% با حق فنی', 'type': 'insurance'},
    46: {'name': 'تکمیلی ملت 20% با حق فنی', 'type': 'insurance'},
    47: {'name': 'تکمیلی ملت 30% با حق فنی', 'type': 'insurance'},
    48: {'name': 'تخفیف دارویی', 'type': 'discount'},
    49: {'name': 'تکمیلی دی 0% بدون حق فنی', 'type': 'insurance'},
    50: {'name': 'تکمیلی دی 10% بدون حق فنی', 'type': 'insurance'},
    51: {'name': 'تکمیلی دی 15% بدون حق فنی', 'type': 'insurance'},
    52: {'name': 'تکمیلی دی 20% بدون حق فنی', 'type': 'insurance'},
    53: {'name': 'تکمیلی دی 25% بدون حق فنی', 'type': 'insurance'},
    54: {'name': 'تکمیلی دی 30% بدون حق فنی', 'type': 'insurance'},
    55: {'name': 'تکمیلی دی 40% بدون حق فنی', 'type': 'insurance'},
    56: {'name': 'تکمیلی ایران 0% بدون حق فنی', 'type': 'insurance'},
    57: {'name': 'تکمیلی ایران 10% بدون حق فنی', 'type': 'insurance'},
    58: {'name': 'تکمیلی ایران 15% بدون حق فنی', 'type': 'insurance'},
    59: {'name': 'تکمیلی ایران 20% بدون حق فنی', 'type': 'insurance'},
    60: {'name': 'تکمیلی ایران 25% بدون حق فنی', 'type': 'insurance'},
    61: {'name': 'تکمیلی ایران 30% بدون حق فنی', 'type': 'insurance'},
    62: {'name': 'تکمیلی ایران 40% بدون حق فنی', 'type': 'insurance'},
    63: {'name': 'تکمیلی دی 5% بدون حق فنی', 'type': 'insurance'},
    64: {'name': 'تکمیلی ایران 5% بدون حق فنی', 'type': 'insurance'},
    65: {'name': 'تکمیلی ملت 10% بدون حق فنی', 'type': 'insurance'},
    66: {'name': 'تکمیلی ملت 20% بدون حق فنی', 'type': 'insurance'},
    67: {'name': 'تکمیلی ملت 30% بدون حق فنی', 'type': 'insurance'},
    68: {'name': 'تکمیلی اس او اس 5%', 'type': 'insurance'},
    69: {'name': 'تکمیلی کوثر 0%', 'type': 'insurance'},
    70: {'name': 'تکمیلی کوثر 5%', 'type': 'insurance'},
    71: {'name': 'تکمیلی کوثر 10%', 'type': 'insurance'},
    72: {'name': 'تکمیلی کوثر 15%', 'type': 'insurance'},
    73: {'name': 'تکمیلی کوثر 20%', 'type': 'insurance'},
    74: {'name': 'تکمیلی کوثر 25%', 'type': 'insurance'},
    75: {'name': 'تکمیلی کوثر 30%', 'type': 'insurance'},
    76: {'name': 'تکمیلی کانون سردفتران 95%', 'type': 'insurance'},
    77: {'name': 'تکمیلی ملت 0% با حق فنی', 'type': 'insurance'},
    78: {'name': 'تکمیلی ملت 0% بدون حق فنی', 'type': 'insurance'},
    79: {'name': 'قطع سرور', 'type': 'other'},
    80: {'name': 'تکمیلی ملت 5% با حق فنی', 'type': 'insurance'},
    81: {'name': 'تکمیلی ملت 5% بدون حق فنی', 'type': 'insurance'},
    82: {'name': 'تکمیلی ملت 15% با حق فنی', 'type': 'insurance'},
    83: {'name': 'تکمیلی ملت 15% بدون حق فنی', 'type': 'insurance'},
    84: {'name': 'تجهیزات', 'type': 'equipment'},
    85: {'name': 'کسورات نسخ', 'type': 'other'}
}


def get_kheyrie_info(code):
    """دریافت اطلاعات تکمیلی از دیکشنری"""
    if not code:
        return None
    return KHEYRIE_MAP.get(code)


# ============================================================
# توابع کمکی
# ============================================================

def get_today_shamsi():
    """تبدیل دقیق تاریخ میلادی امروز به YYYYMMDD شمسی."""
    now = datetime.now()
    gy, gm, gd = now.year, now.month, now.day
    gdm = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    jdm = [0, 31, 31, 31, 31, 31, 30, 30, 30, 30, 30, 29]
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 -
            (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + gdm[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    jm = 0
    while jm < 11 and days >= jdm[jm + 1]:
        days -= jdm[jm + 1]
        jm += 1
    return int(f"{jy}{jm + 1:02d}{days + 1:02d}")


def convert_date(date_int):
    """تبدیل عدد تاریخ به فرمت نمایشی"""
    if not date_int:
        return None
    date_str = str(date_int)
    if len(date_str) == 8:
        return f"{date_str[:4]}/{date_str[4:6]}/{date_str[6:8]}"
    return date_str


def safe_float(val):
    """تبدیل ایمن به float"""
    if val is None or val == '':
        return 0.0
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def format_invoice_time(time_fac=None, create_date=None, date_sabt=None, ntime=None, hour_sabt=None):
    """نمایش ساعت دقیق فاکتور؛ منبع اصلی Ntime است.

    TimeFac در دیتابیس نصب فعلی INT/نامطمئن است و نباید برای نمایش یا فیلتر
    زمانی به آن تکیه شود. Ntime یک DATETIME واقعی و شامل ساعت/دقیقه/ثانیه است.
    """
    import re

    # منبع اصلی: Ntime
    if ntime is not None:
        try:
            return ntime.strftime('%H:%M:%S')
        except Exception:
            raw = str(ntime)
            m = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?', raw)
            if m:
                return f"{int(m.group(1)):02d}:{int(m.group(2)):02d}:{int(m.group(3) or 0):02d}"

    # fallback فقط در صورت نبودن Ntime
    for value in (create_date, date_sabt, time_fac):
        if value is None:
            continue
        try:
            if hasattr(value, 'strftime'):
                return value.strftime('%H:%M:%S')
        except Exception:
            pass
        raw = str(value).strip()
        m = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?', raw)
        if m:
            hh, mm, ss = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                return f"{hh:02d}:{mm:02d}:{ss:02d}"

    if hour_sabt is not None:
        try:
            n = int(hour_sabt)
            if 0 <= n <= 23:
                return f"{n:02d}:00:00"
        except Exception:
            pass
    return ''


def jalali_datetime(jalali_date_int, hour, minute, second=0):
    """تبدیل YYYYMMDD شمسی + زمان به datetime میلادی naive برای مقایسه با Ntime."""
    if jalali_date_int is None:
        return None
    clean = str(jalali_date_int).replace('/', '').replace('-', '').strip()
    if len(clean) != 8 or not clean.isdigit():
        return None
    jy, jm, jd = int(clean[:4]), int(clean[4:6]), int(clean[6:8])
    if jdatetime is None:
        raise RuntimeError('کتابخانه jdatetime برای فیلتر دقیق Ntime نصب نشده است.')
    return jdatetime.datetime(jy, jm, jd, int(hour or 0), int(minute or 0), int(second or 0)).togregorian()


def normalize_date_param(date_str):
    """نرمال‌سازی تاریخ ورودی"""
    if not date_str:
        return None
    clean = date_str.replace('/', '').replace('-', '').replace(' ', '')
    if len(clean) == 8 and clean.isdigit():
        return int(clean)
    return None


def _parse_time_value(value):
    """تبدیل ورودی ساعت به (hour, minute).
    ورودی‌های 08، 08:00، 20:30 و حتی 08:00 PM را پشتیبانی می‌کند.
    """
    if value is None:
        return None
    raw = str(value).strip().upper().replace('٫', ':').replace('：', ':')
    if not raw:
        return None
    ampm = None
    if 'AM' in raw or 'PM' in raw:
        ampm = 'PM' if 'PM' in raw else 'AM'
        raw = raw.replace('AM', '').replace('PM', '').strip()
    try:
        if ':' in raw:
            parts = raw.split(':', 1)
            hour = int(parts[0].strip())
            minute = int(parts[1].strip()[:2] or 0)
        else:
            hour, minute = int(raw), 0
        if ampm:
            if not (1 <= hour <= 12) or not (0 <= minute <= 59):
                return None
            hour = 0 if hour == 12 and ampm == 'AM' else hour
            if ampm == 'PM' and hour != 12:
                hour += 12
        elif not (0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        return hour, minute
    except (ValueError, TypeError):
        return None

def normalize_hour_param(hour_str):
    parsed = _parse_time_value(hour_str)
    return parsed[0] if parsed else None

def normalize_minute_param(minute_str):
    if minute_str is None or minute_str == '':
        return None
    try:
        minute = int(str(minute_str).strip())
        return minute if 0 <= minute <= 59 else None
    except (ValueError, TypeError):
        return None


# ============================================================
# پردازش سریع فاکتور (بدون آیتم‌ها و کارت)
# ============================================================

def process_invoice_header_fast(session, header, item_count=None, sandogh_records=None, kheyrie_records=None, card_mask=None, has_cashier_registration=None):
    """پردازش سریع فاکتور با مبنای پرداخت واقعی صندوق (Sandogh)."""
    try:
        # فقط تراکنش‌های واقعی صندوق؛ State=1.
        if sandogh_records is None:
            sandogh_records = session.query(Sandogh).filter(
                Sandogh.Sh_Noskhe == header.Sh_Noskhe,
                Sandogh.State == 1
            ).all()

        cash_payment = 0.0
        card_payment = 0.0
        discount_amount = 0.0
        payment_count = len(sandogh_records)
        kheyrie_code = None
        cashier_user_id = None
        cash_breakdown = {}
        card_breakdown = {}
        kheyrie_breakdown = {}

        for s in sandogh_records:
            amount = safe_float(s.Mablagh)
            card_amount = safe_float(s.MablaghBaKart)
            # در دیتابیس فعلی NoePardakht برای تراکنش‌های صندوق 1 است؛
            # نوع کارت از MablaghBaKart مشخص می‌شود، نه NoePardakht.
            cash_amount = amount - card_amount
            card_payment += card_amount
            cash_payment += cash_amount

            cashier_name = None
            if s.UserId:
                if cashier_user_id is None:
                    cashier_user_id = s.UserId
                u = get_cached_user(session, s.UserId)
                if u:
                    cashier_name = f"{u.fname or ''} {u.Lname or ''}".strip()
            if not cashier_name:
                cashier_name = f"صندوق/کاربر #{s.UserId}" if s.UserId else 'صندوق نامشخص'

            cash_breakdown[cashier_name] = cash_breakdown.get(cashier_name, 0.0) + cash_amount
            card_breakdown[cashier_name] = card_breakdown.get(cashier_name, 0.0) + card_amount

        # State=50 صرفاً تخفیف/تکمیلی است و جزو وصولی صندوق نیست.
        if kheyrie_records is None:
            kheyrie_records = session.query(Sandogh).filter(
                Sandogh.Sh_Noskhe == header.Sh_Noskhe,
                Sandogh.State == 50
            ).all()
        for s in kheyrie_records:
            amount = safe_float(s.Mablagh)
            discount_amount += amount
            if s.KheyrieCode:
                kheyrie_code = s.KheyrieCode
                k_info = get_kheyrie_info(kheyrie_code)
                kheyrie_name = k_info.get('name', f'کد {kheyrie_code}') if k_info else f'کد {kheyrie_code}'
            else:
                kheyrie_name = 'تخفیف'
            kheyrie_breakdown[kheyrie_name] = kheyrie_breakdown.get(kheyrie_name, 0.0) + amount

        insurance = get_cached_insurance(session, header.CodeSazeMan)
        seller = get_cached_user(session, header.CodeUser)

        total_amount = (
            safe_float(header.JamKolNoskhe) +
            safe_float(header.EzafeDaryafty) +
            safe_float(header.HaghFani)
        )
        insurance_share = safe_float(header.SahmSazeman)

        insurance_breakdown = {}
        if insurance_share > 0 and insurance:
            insurance_breakdown[insurance.Sazeman or 'بیمه'] = insurance_share

        # پرداخت واقعی صندوق فقط cash + card است.
        paid_amount = cash_payment + card_payment
        # SahmBimar منبع معتبر سهم بیمار است. اگر سهم بیمار صفر باشد،
        # فیش نباید به اشتباه «مانده باز» نمایش داده شود؛ حتی اگر جمع
        # محاسباتی gross - insurance - supplementary به علت اختلاف گردکردن
        # یا ثبت تکمیلی در Sandogh عدد مثبت تولید کند.
        patient_share = safe_float(header.SahmBimar)
        customer_due = max(patient_share, 0.0) if patient_share <= 0 else max(total_amount - insurance_share - discount_amount, 0.0)
        remain_amount = max(customer_due - paid_amount, 0.0)

        has_items = (item_count or 0) > 0
        has_base_insurance = insurance_share > 0
        has_supplementary = discount_amount > 0 or bool(kheyrie_code)
        if not has_items:
            invoice_type = 'empty'
        elif patient_share <= 0 and (has_base_insurance or has_supplementary):
            invoice_type = 'insurance_only'
        elif remain_amount <= 0:
            invoice_type = 'paid'
        elif paid_amount > 0:
            invoice_type = 'partial'
        else:
            invoice_type = 'no_payment'

        patient_name = header.BimarName
        if patient_name is None or str(patient_name).strip() in ['0', 'NULL', '']:
            patient_name = 'نامشخص'

        payment_status = invoice_type if invoice_type in ('paid', 'partial', 'no_payment') else (
            'paid' if remain_amount <= 0 else ('partial' if paid_amount > 0 else 'no_payment')
        )

        return {
            'sh_noskhe': header.Sh_Noskhe,
            'code_fac_heder': header.CodeFacHeder,
            'patient_name': patient_name,
            'date_fac': convert_date(header.DateFac),
            'time_fac': format_invoice_time(None, getattr(header, 'CreateDate', None), getattr(header, 'Date_Sabt', None), getattr(header, 'Ntime', None), header.hour_sabt),
            'hour_sabt': header.hour_sabt,
            'total_amount': total_amount,
            'paid_amount': paid_amount,
            'remain_amount': remain_amount,
            'cash_payment': cash_payment,
            'card_payment': card_payment,
            'insurance_share': insurance_share,
            'patient_share': patient_share,
            'has_base_insurance': has_base_insurance,
            'has_supplementary': has_supplementary,
            'coverage_type': ('both' if has_base_insurance and has_supplementary else 'base' if has_base_insurance else 'supplementary' if has_supplementary else 'none'),
            'has_cashier_registration': bool(has_cashier_registration) if has_cashier_registration is not None else bool(sandogh_records),
            'discount': discount_amount,
            'kheyrie_code': kheyrie_code,
            'payment_count': payment_count,
            'payment_status': payment_status,
            'insurance_name': insurance.Sazeman if insurance else 'آزاد',
            'seller_name': f"{seller.fname or ''} {seller.Lname or ''}".strip() if seller else (f"کاربر #{header.CodeUser}" if header.CodeUser else 'کاربر نامشخص'),
            'cashier_name': (f"{get_cached_user(session, cashier_user_id).fname or ''} {get_cached_user(session, cashier_user_id).Lname or ''}".strip()
                             if cashier_user_id and get_cached_user(session, cashier_user_id)
                             else (f"صندوق/کاربر #{cashier_user_id}" if cashier_user_id else 'صندوق نامشخص')),
            'card_mask': card_mask,
            'mobile': header.mobile or '',
            'has_sandogh': payment_count > 0,
            'has_items': has_items,
            'item_count': int(item_count or 0),
            'invoice_type': invoice_type,
            'sale_type': 'normal',
            'sharh': header.sharh or '',
            'items': [],
            'cash_breakdown': cash_breakdown,
            'card_breakdown': card_breakdown,
            'insurance_breakdown': insurance_breakdown,
            'kheyrie_breakdown': kheyrie_breakdown
        }
    except Exception as e:
        logger.error(f"Error processing invoice {header.Sh_Noskhe}: {e}")
        logger.error(traceback.format_exc())
        return None


# ============================================================
# پردازش کامل فاکتور (با آیتم‌ها)
# ============================================================

def process_invoice_header_full(session, header):
    """پردازش کامل فاکتور - برای جزئیات"""
    try:
        # دریافت اطلاعات پایه با تابع سریع
        base_data = process_invoice_header_fast(session, header)
        if not base_data:
            return None

        # دریافت آیتم‌ها
        items = []
        radif_records = session.query(FacRadif).filter(
            FacRadif.CodeFacHeder == header.CodeFacHeder
        ).all()

        for r in radif_records:
            drug_name = None
            if r.Code:
                kala_obj = session.query(Kala).filter(Kala.Code == r.Code).first()
                if kala_obj:
                    drug_name = kala_obj.FaName

            items.append({
                'Code': r.Code,
                'DrugName': drug_name or 'نامشخص',
                'Ted': safe_float(r.Ted),
                'Gh': safe_float(r.Gh),
                'JamRadif': safe_float(r.JamRadif),
                'SahmSazeman': safe_float(r.SahmSazeman),
                'SahmBimar': safe_float(r.SahmBimar)
            })

        base_data['items'] = items

        # دریافت شماره کارت (فقط در جزئیات)
        card_mask = None
        if header.Sh_Noskhe:
            try:
                pos_log = session.query(PosLog).filter(
                    and_(
                        PosLog.sh_SHFactor == header.Sh_Noskhe,
                        PosLog.state == 2,
                        PosLog.RESPONSE_CODE == '00'
                    )
                ).first()
                if pos_log and pos_log.CARD_NUMBER_MASK:
                    card_mask = pos_log.CARD_NUMBER_MASK
            except Exception:
                pass

        # اگر PosLog شماره کارت نداشت، عمداً شماره کارت جعلی از MablaghBaKart
        # تولید نمی‌کنیم؛ MablaghBaKart مبلغ است نه شماره کارت.

        if card_mask and len(str(card_mask)) > 4:
            card_str = str(card_mask)
            if '-' not in card_str:
                if len(card_str) >= 16:
                    card_mask = f"****-****-****-{card_str[-4:]}"
                elif len(card_str) >= 8:
                    card_mask = f"****-{card_str[-4:]}"

        base_data['card_mask'] = card_mask

        return base_data
    except Exception as e:
        logger.error(f"Error processing invoice full {header.Sh_Noskhe}: {e}")
        return None


# ============================================================
# TEST
# ============================================================

@reports_bp.route('/test', methods=['GET'])
def test_route():
    return jsonify({
        'success': True,
        'message': '✅ reports_bp کار می‌کند!'
    })


REPORTS_APP_VERSION = '1.0.39'

# ============================================================
# PING
# ============================================================

@reports_bp.route('/version', methods=['GET'])
def reports_version():
    return jsonify({'success': True, 'version': REPORTS_APP_VERSION})


@reports_bp.route('/ping', methods=['GET'])
def ping():
    return jsonify({
        'success': True,
        'message': 'pong'
    })


# ============================================================
# گزارش پیشرفته (بهینه‌سازی شده)
# ============================================================

@reports_bp.route('/advanced-final', methods=['GET'])
def get_advanced_report():
    """گزارش پیشرفته؛ فروش از FacHeder و وصول واقعی از Sandogh."""
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    page = max(request.args.get('page', 1, type=int), 1)
    per_page = max(1, min(request.args.get('per_page', 10000, type=int), 10000))
    sh_noskhe = request.args.get('sh_noskhe', '')
    hour_from = normalize_hour_param(request.args.get('hour_from', ''))
    hour_to = normalize_hour_param(request.args.get('hour_to', ''))
    minute_from = normalize_minute_param(request.args.get('minute_from', ''))
    minute_to = normalize_minute_param(request.args.get('minute_to', ''))

    date_from_int = normalize_date_param(date_from)
    date_to_int = normalize_date_param(date_to)

    # برای جلوگیری از جستجوی ناخواسته کل تاریخچه، اگر کاربر تاریخ وارد نکرده
    # گزارش به صورت پیش‌فرض فقط برای امروز اجرا می‌شود.
    if date_from_int is None and date_to_int is None:
        today_int = get_today_shamsi()
        date_from_int = today_int
        date_to_int = today_int
        logger.info(f"📅 تاریخ گزارش خالی بود؛ استفاده از امروز: {today_int}")

    # وقتی تاریخ شروع و پایان یک روز هستند، کل فاکتورهای همان روز یکجا برگردانده می‌شوند.
    # در این حالت pagination عمداً غیرفعال است تا کاربر مجبور به «بارگذاری بیشتر» نباشد.
    # حالت روزانه: وقتی کاربر یک روز مشخص را انتخاب کرده، تمام فاکتورهای همان روز
    # باید در یک پاسخ برگردد؛ محدودیت 500تایی نباید روی این حالت اعمال شود.
    force_all_day = str(request.args.get('all_day', '')).lower() in ('1', 'true', 'yes')
    single_day_mode = (
        date_from_int is not None
        and date_to_int is not None
        and date_from_int == date_to_int
    ) or (
        force_all_day and date_from_int is not None and date_to_int is not None
    )
    from_min = (hour_from if hour_from is not None else 0) * 60 + (minute_from or 0)
    to_min = (hour_to if hour_to is not None else 23) * 60 + (minute_to if minute_to is not None else 59)
    has_time_filter = any(v is not None for v in (hour_from, hour_to, minute_from, minute_to))

    logger.info(
        f"📊 گزارش پیشرفته | page={page} per_page={per_page} "
        f"date_from={date_from} date_to={date_to} "
        f"time_from={hour_from}:{minute_from} time_to={hour_to}:{minute_to} "
        f"single_day={single_day_mode} all_day={force_all_day}"
    )

    session = SessionLocal()
    try:
        query = session.query(
            FacHeder.Sh_Noskhe,
            FacHeder.CodeFacHeder,
            FacHeder.BimarName,
            FacHeder.DateFac,
            FacHeder.JamKolNoskhe,
            FacHeder.EzafeDaryafty,
            FacHeder.HaghFani,
            FacHeder.SahmSazeman,
            FacHeder.SahmBimar,
            FacHeder.CodeSazeMan,
            FacHeder.CodeUser,
            FacHeder.mobile,
            FacHeder.sharh,
            FacHeder.hour_sabt,
            FacHeder.CreateDate,
            FacHeder.Date_Sabt,
            FacHeder.Ntime
        )

        # ========================================================
        # بازه تاریخ/زمان واقعی
        # --------------------------------------------------------
        # وقتی ساعت وارد شده باشد، «از تاریخ + از ساعت» و
        # «تا تاریخ + تا ساعت» به یک بازه DATETIME واقعی تبدیل می‌شوند.
        # بنابراین بازه‌هایی مثل 14050628 16:00 تا 14050629 13:00
        # و 14050628 23:45 تا 14050629 08:00 درست هستند.
        # ========================================================
        start_dt = None
        end_dt = None
        end_exclusive = None

        if has_time_filter:
            if date_from_int is None or date_to_int is None:
                raise ValueError('برای فیلتر ساعتی، «از تاریخ» و «تا تاریخ» هر دو باید وارد شوند.')
            if hour_from is None or minute_from is None or hour_to is None or minute_to is None:
                raise ValueError('برای فیلتر ساعتی، ساعت و دقیقه شروع و پایان هر دو باید مشخص باشند.')

            start_dt = jalali_datetime(date_from_int, hour_from, minute_from, 0)
            end_dt = jalali_datetime(date_to_int, hour_to, minute_to, 0)
            if start_dt is None or end_dt is None:
                raise ValueError('بازه تاریخ/زمان نامعتبر است.')
            if end_dt < start_dt:
                raise ValueError('بازه زمانی پایان نمی‌تواند قبل از شروع باشد.')

            # پایان exclusive است؛ 13:00 یعنی تمام تراکنش‌های دقیقه 13:00.
            end_exclusive = end_dt + timedelta(minutes=1)
            query = query.filter(
                FacHeder.Ntime >= start_dt,
                FacHeder.Ntime < end_exclusive
            )
        else:
            if date_from_int is not None:
                query = query.filter(FacHeder.DateFac >= date_from_int)
            if date_to_int is not None:
                query = query.filter(FacHeder.DateFac <= date_to_int)

        if sh_noskhe and sh_noskhe.isdigit():
            query = query.filter(FacHeder.Sh_Noskhe == int(sh_noskhe))

        query = query.filter(FacHeder.CodeSazeMan != 2000)

        # فاکتور بدون کالا که قبلاً واقعاً پرداخت شده، از گزارش عملیاتی حذف می‌شود.
        # فاکتور بدون کالا ولی بدون پرداخت همچنان قابل مشاهده است.
        has_items_exists = session.query(FacRadif.CodeRadifFac).filter(
            FacRadif.CodeFacHeder == FacHeder.CodeFacHeder
        ).exists()
        has_payment_exists = session.query(Sandogh.Sandogh).filter(
            Sandogh.Sh_Noskhe == FacHeder.Sh_Noskhe,
            Sandogh.State == 1,
            func.coalesce(Sandogh.Mablagh, 0) != 0
        ).exists()
        query = query.filter(or_(has_items_exists, ~has_payment_exists))

        total_count = query.count()

        # خلاصه سراسری گزارش، نه فقط صفحه جاری.
        matched_headers = query.with_entities(FacHeder.Sh_Noskhe).distinct().subquery()
        matched_codes = query.with_entities(FacHeder.CodeFacHeder).distinct().subquery()
        matched_invoice_rows = query.with_entities(
            FacHeder.CodeFacHeder.label('CodeFacHeder'),
            (func.coalesce(FacHeder.JamKolNoskhe, 0) +
             func.coalesce(FacHeder.EzafeDaryafty, 0) +
             func.coalesce(FacHeder.HaghFani, 0)).label('TotalAmount'),
            func.coalesce(FacHeder.SahmSazeman, 0).label('InsuranceAmount'),
            func.coalesce(FacHeder.SahmBimar, 0).label('PatientAmount')
        ).distinct().subquery()

        invoice_sum_row = session.query(
            func.coalesce(func.sum(matched_invoice_rows.c.TotalAmount), 0),
            func.coalesce(func.sum(matched_invoice_rows.c.InsuranceAmount), 0),
            func.coalesce(func.sum(matched_invoice_rows.c.PatientAmount), 0)
        ).one()

        # ========================================================
        # صورت جلسه صندوق - مبنای واقعی سیستم داروخانه
        # --------------------------------------------------------
        # این گزارش باید با منطق SP_LstSandoghNew / SP_LstSandoghNewSum
        # هم‌خوان باشد؛ جمع ساده State=1 کافی نیست.
        #
        # قواعد منبع:
        #   فروش   : State IN (1,90) و Mablagh > -1
        #   مرجوعی : State IN (1,91) و Mablagh < 0
        #   تخفیف  : State = 50
        #   کارت    : MablaghBaKart
        #   نقدی    : Mablagh - MablaghBaKart
        #   خیریه   : در گزارش حسابداری حذف می‌شود
        #
        # نکته مهم: زمان صندوق = TimeSandogh، نه Ntime فاکتور.
        # ========================================================
        from sqlalchemy import text as sa_text

        sandogh_where = ["ISNULL(KheyrieCode, 0) = 0"]
        sandogh_params = {}

        if has_time_filter:
            # بازه کامل DATETIME؛ بنابراین عبور از نیمه‌شب نیز صحیح است.
            sandogh_where.append("TimeSandogh >= :sand_start")
            sandogh_where.append("TimeSandogh < :sand_end")
            sandogh_params['sand_start'] = start_dt
            sandogh_params['sand_end'] = end_exclusive
        else:
            # V1.0.47: دقیقاً مثل گزارش FastReport (Shif3Jam.fr3):
            #   TimeSandogh BETWEEN (تاریخ شروع 00:00) AND (تاریخ پایان + 24 ساعت)
            # قبلاً روی DateDaryaft فیلتر می‌شد که با TimeSandogh هم‌خوان نبود.
            d_from = date_from_int if date_from_int is not None else date_to_int
            d_to = date_to_int if date_to_int is not None else date_from_int
            if d_from is not None:
                sandogh_where.append("TimeSandogh BETWEEN :sand_start AND :sand_end")
                sandogh_params['sand_start'] = jalali_datetime(d_from, 0, 0, 0)
                sandogh_params['sand_end'] = jalali_datetime(d_to, 0, 0, 0) + timedelta(hours=24)

        sandogh_where_sql = " AND ".join(sandogh_where)

        # V1.0.47: فرمول‌ها دقیقاً مطابق Shif3Jam.fr3 (بدون فیلتر State)
        #   کل فروش   = SUM(Mablagh) برای Mablagh > 0
        #   برگشتی    = SUM(Mablagh) برای Mablagh < 0
        #   کارتی     = SUM(MablaghBaKart) همه‌ی ردیف‌ها
        #   نقدی      = (کل فروش + برگشتی) - کارتی
        #   تخفیف     = State = 50 (فقط نمایشی، جدا از جمع‌های بالا)
        cashier_sql = sa_text(f"""
            SELECT
                UserId,
                COUNT(CASE WHEN Mablagh > 0 THEN 1 END) AS SaleCount,
                COALESCE(SUM(CASE WHEN Mablagh > 0 THEN Mablagh END), 0) AS SaleAmount,
                COALESCE(SUM(ISNULL(MablaghBaKart, 0)), 0) AS CardAmount,
                COUNT(CASE WHEN Mablagh < 0 THEN 1 END) AS ReturnCount,
                COALESCE(SUM(CASE WHEN Mablagh < 0 THEN Mablagh END), 0) AS ReturnAmount,
                COALESCE(SUM(CASE WHEN State = 50 THEN Mablagh ELSE 0 END), 0) AS DiscountAmount,
                COUNT(CASE WHEN State = 50 THEN 1 END) AS DiscountCount
            FROM dbo.Sandogh
            WHERE {sandogh_where_sql}
            GROUP BY UserId
            ORDER BY UserId
        """)

        cashier_rows = session.execute(cashier_sql, sandogh_params).fetchall()

        cashier_stats = {}
        for row in cashier_rows:
            user_id = row[0]
            sale = safe_float(row[2])
            card_amount = safe_float(row[3])
            return_amount = safe_float(row[5])  # منفی
            discount_amount = safe_float(row[6])
            cash_amount = sale - card_amount
            net_amount = sale + return_amount

            u = get_cached_user(session, user_id)
            if u:
                name = f"{u.fname or ''} {u.Lname or ''}".strip()
            else:
                name = f"صندوق/کاربر #{user_id}" if user_id else 'صندوق نامشخص'

            cashier_stats[name] = {
                'cash': cash_amount,
                'card': card_amount,
                'total': sale,
                'net': net_amount,
                'return_total': return_amount,
                'count': int(row[1] or 0),
                'return_count': int(row[4] or 0),
                'discount': discount_amount,
                'discount_count': int(row[7] or 0),
                'user_id': user_id,
                # برای سازگاری با UI قدیمی
                'return_card': 0.0,
                'return_cash': return_amount
            }

        # جمع دقیق صورت جلسه صندوق؛ این اعداد مستقل از فاکتور هستند.
        session_total_sale = sum(float(v.get('total', 0) or 0) for v in cashier_stats.values())
        session_total_return = sum(float(v.get('return_total', 0) or 0) for v in cashier_stats.values())
        session_total_net = session_total_sale + session_total_return
        session_total_card = sum(float(v.get('card', 0) or 0) for v in cashier_stats.values())
        session_total_cash = sum(float(v.get('cash', 0) or 0) for v in cashier_stats.values()) + session_total_return
        session_total_discount = sum(float(v.get('discount', 0) or 0) for v in cashier_stats.values())
        session_discount_count = sum(int(v.get('discount_count', 0) or 0) for v in cashier_stats.values())
        session_sale_count = sum(int(v.get('count', 0) or 0) for v in cashier_stats.values())
        session_return_count = sum(int(v.get('return_count', 0) or 0) for v in cashier_stats.values())

        # این فیلدها برای پاسخ API نگه داشته می‌شوند؛ اما مبالغ صورت جلسه
        # از متغیرهای session_* تأمین می‌شوند، نه از جمع خام State=1.
        global_sandogh = (session_sale_count, session_total_net, session_total_card)
        global_discount = session_total_discount
        total_return_count = session_return_count
        total_return_amount = abs(session_total_return)
        total_return_card = 0.0

        total_amount = safe_float(invoice_sum_row[0])
        insurance_total = safe_float(invoice_sum_row[1])
        total_paid = session_total_net
        total_card = session_total_card
        total_cash = session_total_cash
        total_remain = max(total_amount - insurance_total - safe_float(global_discount) - total_paid, 0)

        # یک روز = تمام فاکتورهای همان روز در یک پاسخ.
        # حتی اگر per_page=500 یا مقدار دیگری از Frontend قدیمی ارسال شود،
        # در single_day_mode هیچ LIMIT/OFFSETای اعمال نمی‌شود.
        # بازه چندروزه = pagination معمولی برای جلوگیری از بارگذاری حجیم.
        if single_day_mode:
            # مهم: در گزارش یک روز، LIMIT/OFFSET به هیچ وجه اعمال نمی‌شود.
            offset = 0
            results = query.order_by(
                FacHeder.DateFac.desc(), FacHeder.Sh_Noskhe.desc()
            ).all()
            has_more = False
        else:
            offset = (page - 1) * per_page
            results = query.order_by(
                FacHeder.DateFac.desc(), FacHeder.Sh_Noskhe.desc()
            ).offset(offset).limit(per_page + 1).all()
            has_more = len(results) > per_page
            if has_more:
                results = results[:per_page]

        codes = [r.CodeFacHeder for r in results]
        item_counts = {}
        if codes:
            rows = session.query(
                FacRadif.CodeFacHeder,
                func.count(FacRadif.CodeRadifFac)
            ).filter(FacRadif.CodeFacHeder.in_(codes)).group_by(FacRadif.CodeFacHeder).all()
            item_counts = {int(code): int(cnt) for code, cnt in rows}

        # یک بار همه پرداخت‌های صفحه را می‌گیریم تا برای هر فیش query جداگانه نزنیم.
        page_shs = [r.Sh_Noskhe for r in results if r.Sh_Noskhe is not None]
        sandogh_by_sh = {}
        if page_shs:
            payment_rows = session.query(Sandogh).filter(
                Sandogh.Sh_Noskhe.in_(page_shs),
                Sandogh.State.in_([1, 50, 90, 91])
            ).all()
            for s in payment_rows:
                sandogh_by_sh.setdefault(s.Sh_Noskhe, []).append(s)

        # شماره کارت موفق POS را یکجا می‌گیریم تا برای 1000+ فاکتور N+1 Query ایجاد نشود.
        card_by_sh = {}
        if page_shs:
            pos_rows = session.query(
                PosLog.sh_SHFactor, PosLog.CARD_NUMBER_MASK
            ).filter(
                PosLog.sh_SHFactor.in_(page_shs),
                PosLog.state == 2,
                PosLog.RESPONSE_CODE == '00',
                PosLog.CARD_NUMBER_MASK.isnot(None),
                PosLog.CARD_NUMBER_MASK != ''
            ).order_by(PosLog.id.desc()).all()
            for sh_factor, mask in pos_rows:
                if sh_factor not in card_by_sh:
                    card_by_sh[sh_factor] = mask

        data = []
        for header in results:
            rows_for_invoice = sandogh_by_sh.get(header.Sh_Noskhe, [])
            state1 = [s for s in rows_for_invoice if s.State == 1]
            state50 = [s for s in rows_for_invoice if s.State == 50]
            cashier_registered = any(s.State in (1, 90, 91) for s in rows_for_invoice)
            processed = process_invoice_header_fast(
                session, header, item_counts.get(header.CodeFacHeder, 0),
                sandogh_records=state1, kheyrie_records=state50,
                card_mask=card_by_sh.get(header.Sh_Noskhe),
                has_cashier_registration=cashier_registered
            )
            if processed:
                raw_mask = processed.get('card_mask')
                if raw_mask:
                    raw = str(raw_mask).strip()
                    if '-' not in raw and len(raw) >= 16 and raw.isdigit():
                        processed['card_mask'] = f"****-****-****-{raw[-4:]}"
                data.append(processed)

        page_stats = {
            'total': total_count,
            'paid': sum(1 for d in data if d.get('payment_status') == 'paid'),
            'partial': sum(1 for d in data if d.get('payment_status') == 'partial'),
            'no_payment': sum(1 for d in data if d.get('payment_status') == 'no_payment'),
            'empty': sum(1 for d in data if d.get('invoice_type') == 'empty'),
            'insurance_only': sum(1 for d in data if d.get('invoice_type') == 'insurance_only'),
            'total_amount': total_amount,
            'total_paid': total_paid,
            'total_remain': total_remain,
            'cash': total_cash,
            'card': total_card,
            'insurance': insurance_total,
            'discount': safe_float(global_discount),
            'sandogh_rows': int(global_sandogh[0] or 0),
            'return_count': total_return_count,
            'return_amount': total_return_amount,
            'return_card': total_return_card,
            'return_cash': total_return_amount - total_return_card,
        }

        return jsonify({
            'success': True,
            'data': data,
            'count': len(data),
            'page': page,
            'per_page': len(results) if single_day_mode else per_page,
            'has_more': has_more,
            'single_day_mode': single_day_mode,
            'total': total_count,
            'stats': page_stats,
            'cashier_stats': cashier_stats
        })

    except Exception as e:
        logger.error(f"Error in advanced report: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e), 'traceback': traceback.format_exc()}), 500
    finally:
        session.close()


@reports_bp.route('/whatsapp', methods=['GET'])
def get_whatsapp_report():
    """گزارش نسخه‌هایی که در توضیحاتشان به واتساپ اشاره شده است."""
    date_from = normalize_date_param(request.args.get('date_from', ''))
    date_to = normalize_date_param(request.args.get('date_to', ''))
    session = SessionLocal()
    try:
        query = session.query(
            FacHeder.Sh_Noskhe, FacHeder.CodeFacHeder, FacHeder.BimarName,
            FacHeder.DateFac, FacHeder.Ntime, FacHeder.sharh,
            FacHeder.CodeUser
        ).filter(
            FacHeder.sharh.isnot(None),
            FacHeder.sharh != ''
        )
        # تفاوت‌های رایج نگارشی «واتساپ»، «واتس آپ» و «وتس آپ»
        whatsapp_terms = ('%واتساپ%', '%واتس آپ%', '%واتس‌اپ%',
                          '%واتساپ%', '%وتس آپ%', '%whatsapp%')
        query = query.filter(or_(*[FacHeder.sharh.ilike(term)
                                   for term in whatsapp_terms]))
        if date_from:
            query = query.filter(FacHeder.DateFac >= date_from)
        if date_to:
            query = query.filter(FacHeder.DateFac <= date_to)
        rows = query.order_by(FacHeder.DateFac.desc(),
                              FacHeder.CodeFacHeder.desc()).all()
        return jsonify({
            'success': True,
            'count': len(rows),
            'data': [{
                'sh_noskhe': row.Sh_Noskhe,
                'code_fac_heder': row.CodeFacHeder,
                'patient_name': row.BimarName or 'نامشخص',
                'date_fac': convert_date(row.DateFac),
                'time_fac': format_invoice_time(None, None, None, getattr(row, 'Ntime', None), None),
                'description': row.sharh or '',
                'code_user': row.CodeUser
            } for row in rows]
        })
    except Exception as e:
        logger.error(f"Error in WhatsApp report: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        session.close()


@reports_bp.route('/changes', methods=['GET'])
def get_change_report():
    """نمایش تغییرات ثبت‌شده در logdb برای بررسی عملکرد کاربران."""
    date_from = normalize_date_param(request.args.get('date_from', ''))
    date_to = normalize_date_param(request.args.get('date_to', ''))
    limit = max(1, min(request.args.get('limit', 500, type=int), 2000))
    session = SessionLocal()
    try:
        clauses = []
        params = {'limit': limit}
        if date_from:
            clauses.append('[Shamsi] >= :date_from')
            params['date_from'] = date_from
        if date_to:
            clauses.append('[Shamsi] <= :date_to')
            params['date_to'] = date_to
        where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''
        select_sql = f"""
            SELECT TOP (:limit)
                [ID], [CodeFacHeder], [Sh_Noskhe], [CodeUserChanged],
                [Login_name], [userNameChanged], [Shamsi], [DateChanged],
                [StateChanged], [CodeUser], [CodeUser_old],
                [JamKolPardakht], [JamKolPardakht_old],
                [Takhfif], [Takhfif_old], [SahmBimar], [SahmBimar_old]
            FROM {{log_table}}
            {where}
            ORDER BY [ID] DESC
        """

        # نام لاگ در نصب‌های مختلف متفاوت است: گاهی logdb یک Database است،
        # گاهی Schema و گاهی جدول در همان دیتابیس Drug قرار دارد.
        log_tables = (
            '[logdb].[dbo].[FacHederLog]',
            '[Drug].[dbo].[FacHederLog]',
            '[Drug].[logdb].[FacHederLog]',
            '[dbo].[FacHederLog]',
        )
        rows = None
        last_error = None
        for log_table in log_tables:
            try:
                rows = session.execute(
                    text(select_sql.format(log_table=log_table)), params
                ).mappings().all()
                logger.info("Change log source selected: %s", log_table)
                break
            except Exception as exc:
                session.rollback()
                last_error = exc

        if rows is None:
            raise RuntimeError(
                'جدول لاگ پیدا نشد. مسیرهای بررسی‌شده: ' +
                '، '.join(log_tables) +
                '. نام Database/Schema جدول FacHederLog را بررسی کنید.'
            ) from last_error
        changes = []
        pairs = (
            ('CodeUser', 'CodeUser_old'),
            ('JamKolPardakht', 'JamKolPardakht_old'),
            ('Takhfif', 'Takhfif_old'),
            ('SahmBimar', 'SahmBimar_old'),
        )
        for row in rows:
            changed_fields = [new for new, old in pairs
                              if row.get(new) != row.get(old)]
            changes.append({
                'id': row.get('ID'),
                'code_fac_heder': row.get('CodeFacHeder'),
                'sh_noskhe': row.get('Sh_Noskhe'),
                'user': row.get('userNameChanged') or row.get('Login_name') or 'نامشخص',
                'date': row.get('Shamsi'),
                'changed_at': str(row.get('DateChanged') or ''),
                'changed_fields': changed_fields,
                'state_changed': row.get('StateChanged'),
                'values': {name: row.get(name) for name, _ in pairs},
                'old_values': {old: row.get(old) for _, old in pairs},
            })
        return jsonify({'success': True, 'count': len(changes), 'data': changes})
    except Exception as e:
        logger.error(f"Error in change report: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        session.close()


# ============================================================
# گزارش ساده فاکتورها
# ============================================================

@reports_bp.route('/invoices', methods=['GET'])
def get_invoices_report():
    filter_type = request.args.get('filter', 'all')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    limit = request.args.get('limit', 200, type=int)
    sh_noskhe = request.args.get('sh_noskhe', '')

    limit = max(1, min(limit, 500))

    session = SessionLocal()
    try:
        query = session.query(
            FacHeder.Sh_Noskhe,
            FacHeder.CodeFacHeder,
            FacHeder.BimarName,
            FacHeder.DateFac,
            FacHeder.JamKolNoskhe,
            FacHeder.EzafeDaryafty,
            FacHeder.HaghFani,
            FacHeder.SahmSazeman,
            FacHeder.SahmBimar,
            FacHeder.CodeSazeMan,
            FacHeder.CodeUser,
            FacHeder.mobile
        )

        today_int = get_today_shamsi()

        if filter_type == 'today':
            query = query.filter(FacHeder.DateFac == today_int)
        elif filter_type == 'week':
            week_ago = datetime.now() - timedelta(days=7)
            week_ago_int = int(f"{week_ago.year}{week_ago.month:02d}{week_ago.day:02d}")
            query = query.filter(FacHeder.DateFac >= week_ago_int)
        elif filter_type == 'month':
            month_ago = datetime.now() - timedelta(days=30)
            month_ago_int = int(f"{month_ago.year}{month_ago.month:02d}{month_ago.day:02d}")
            query = query.filter(FacHeder.DateFac >= month_ago_int)
        elif filter_type == 'paid':
            subquery = session.query(Sandogh.Sh_Noskhe).subquery()
            query = query.filter(FacHeder.Sh_Noskhe.in_(subquery))
        elif filter_type == 'unpaid':
            subquery = session.query(Sandogh.Sh_Noskhe).subquery()
            query = query.filter(~FacHeder.Sh_Noskhe.in_(subquery))
        elif filter_type == 'insurance':
            query = query.filter(FacHeder.CodeSazeMan != 2000)

        if date_from:
            date_int = normalize_date_param(date_from)
            if date_int:
                query = query.filter(FacHeder.DateFac >= date_int)

        if date_to:
            date_int = normalize_date_param(date_to)
            if date_int:
                query = query.filter(FacHeder.DateFac <= date_int)

        if sh_noskhe and sh_noskhe.isdigit():
            query = query.filter(FacHeder.Sh_Noskhe == int(sh_noskhe))

        query = query.filter(FacHeder.Sh_Noskhe > 0)
        query = query.order_by(FacHeder.CodeFacHeder.desc())

        results = query.limit(limit).all()

        data = []
        for header in results:
            processed = process_invoice_header_fast(session, header)
            if processed:
                data.append(processed)

        stats = {
            'total': len(data),
            'paid': len([d for d in data if d.get('has_sandogh', False)]),
            'unpaid': len([d for d in data if not d.get('has_sandogh', False)]),
            'total_amount': sum(d.get('total_amount', 0) for d in data)
        }

        return jsonify({
            'success': True,
            'data': data,
            'stats': stats,
            'count': len(data),
            'filter': filter_type
        })

    except Exception as e:
        logger.error(f"Error in invoices report: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# جزئیات یک فاکتور (با آیتم‌ها و کارت)
# ============================================================

@reports_bp.route('/invoice/<int:code_fac_heder>', methods=['GET'])
def get_invoice_detail(code_fac_heder):
    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.CodeFacHeder == code_fac_heder
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'نسخه یافت نشد'
            }), 404

        processed = process_invoice_header_full(session, header)

        if not processed:
            return jsonify({
                'success': False,
                'message': 'خطا در پردازش فاکتور'
            }), 500

        return jsonify({
            'success': True,
            'data': processed
        })

    except Exception as e:
        logger.error(f"Error in invoice detail: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# جزئیات پرداخت‌ها (کلیک روی ستون «پرداختی»)
# ============================================================

@reports_bp.route('/invoice/<int:code_fac_heder>/sandogh', methods=['GET'])
def get_invoice_sandogh_detail(code_fac_heder):
    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.CodeFacHeder == code_fac_heder
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'نسخه یافت نشد'
            }), 404

        sandogh_records = session.query(Sandogh).filter(
            Sandogh.Sh_Noskhe == header.Sh_Noskhe
        ).order_by(
            Sandogh.DateDaryaft,
            Sandogh.TimeSandogh
        ).all()

        rows = []
        for s in sandogh_records:
            user_name = None
            if s.UserId:
                u = session.query(Users).filter(Users.Id == s.UserId).first()
                if u:
                    user_name = f"{u.fname} {u.Lname}"

            if s.State == 1:
                if s.NoePardakht == 1:
                    kind = 'کارتی'
                elif s.NoePardakht == 2:
                    kind = 'نقدی'
                else:
                    kind = 'سایر'
            elif s.State == 50:
                kind = 'تخفیف / بیمه تکمیلی'
            else:
                kind = 'نامشخص'

            rows.append({
                'sandogh_id': s.Sandogh,
                'amount': safe_float(s.Mablagh),
                'kind': kind,
                'state': s.State,
                'date': convert_date(s.DateDaryaft),
                'time': s.TimeSandogh or '',
                'user_name': user_name or 'نامشخص',
                'note': s.Toziht or ''
            })

        return jsonify({
            'success': True,
            'sh_noskhe': header.Sh_Noskhe,
            'data': rows
        })

    except Exception as e:
        logger.error(f"Error in invoice sandogh detail: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# افراد ثبت‌کننده (کلیک روی ستون «شماره نسخه»)
# ============================================================

@reports_bp.route('/invoice/<int:code_fac_heder>/registrars', methods=['GET'])
def get_invoice_registrars(code_fac_heder):
    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.CodeFacHeder == code_fac_heder
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'نسخه یافت نشد'
            }), 404

        people = []

        def add_person(role, user_id):
            if not user_id:
                return
            u = session.query(Users).filter(Users.Id == user_id).first()
            people.append({
                'role': role,
                'user_id': user_id,
                'name': f"{u.fname} {u.Lname}" if u else 'نامشخص'
            })

        add_person('فروشنده', header.CodeUser)

        sandogh_records = session.query(Sandogh).filter(
            Sandogh.Sh_Noskhe == header.Sh_Noskhe
        ).all()

        seen_cashiers = set()
        for s in sandogh_records:
            if s.UserId and s.UserId not in seen_cashiers:
                seen_cashiers.add(s.UserId)
                add_person('صندوقدار', s.UserId)
            if s.CodeMasolFani and s.CodeMasolFani not in seen_cashiers:
                seen_cashiers.add(s.CodeMasolFani)
                add_person('مسئول فنی', s.CodeMasolFani)

        return jsonify({
            'success': True,
            'sh_noskhe': header.Sh_Noskhe,
            'data': people
        })

    except Exception as e:
        logger.error(f"Error in invoice registrars: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# تفکیک بانکی (کلیک روی ستون «بانکی»)
# ============================================================

@reports_bp.route('/invoice/<int:code_fac_heder>/banks', methods=['GET'])
def get_invoice_bank_detail(code_fac_heder):
    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.CodeFacHeder == code_fac_heder
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'نسخه یافت نشد'
            }), 404

        pos_logs = session.query(PosLog).filter(
            and_(
                PosLog.sh_SHFactor == header.Sh_Noskhe,
                PosLog.state == 2
            )
        ).all()

        banks = {}
        for p in pos_logs:
            key = p.TERMINAL_ID or 'نامشخص'
            if key not in banks:
                banks[key] = {
                    'terminal_id': key,
                    'amount': 0.0,
                    'card_mask': p.CARD_NUMBER_MASK,
                    'count': 0,
                    'success': 0
                }

            banks[key]['count'] += 1
            if p.RESPONSE_CODE == '00':
                banks[key]['success'] += 1
                banks[key]['amount'] += safe_float(p.AFFECTIVE_AMOUNT or p.Amount)

        if not banks:
            sandogh_records = session.query(Sandogh).filter(
                and_(
                    Sandogh.Sh_Noskhe == header.Sh_Noskhe,
                    Sandogh.State == 1,
                    Sandogh.NoePardakht == 1
                )
            ).all()

            card_total = sum(safe_float(s.Mablagh) for s in sandogh_records)
            if card_total > 0:
                banks['نامشخص'] = {
                    'terminal_id': None,
                    'amount': card_total,
                    'card_mask': None,
                    'count': len(sandogh_records),
                    'success': len(sandogh_records)
                }

        return jsonify({
            'success': True,
            'sh_noskhe': header.Sh_Noskhe,
            'data': list(banks.values())
        })

    except Exception as e:
        logger.error(f"Error in invoice bank detail: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# نمودار
# ============================================================

@reports_bp.route('/chart', methods=['GET'])
def get_chart_data():
    period = request.args.get('period', 'daily')

    session = SessionLocal()
    try:
        if period == 'daily':
            today = datetime.now()
            today_int = get_today_shamsi()
            labels = []
            paid_data = []
            unpaid_data = []

            for i in range(6, -1, -1):
                d_int = today_int - i
                subquery = session.query(Sandogh.Sh_Noskhe).subquery()

                paid_amount = session.query(
                    func.sum(FacHeder.JamKolPardakht)
                ).filter(
                    and_(
                        FacHeder.DateFac == d_int,
                        FacHeder.Sh_Noskhe.in_(subquery)
                    )
                ).scalar() or 0

                unpaid_amount = session.query(
                    func.sum(FacHeder.JamKolPardakht)
                ).filter(
                    and_(
                        FacHeder.DateFac == d_int,
                        ~FacHeder.Sh_Noskhe.in_(subquery)
                    )
                ).scalar() or 0

                d = today - timedelta(days=i)
                labels.append(f"{d.month}/{d.day}")
                paid_data.append(float(paid_amount))
                unpaid_data.append(float(unpaid_amount))

            chart_data = [
                {'label': labels[i], 'paid': paid_data[i], 'unpaid': unpaid_data[i]}
                for i in range(7)
            ]
        else:
            chart_data = [
                {'label': 'هفته 1', 'paid': 5000000, 'unpaid': 1500000},
                {'label': 'هفته 2', 'paid': 6000000, 'unpaid': 1000000},
                {'label': 'هفته 3', 'paid': 4500000, 'unpaid': 2000000},
                {'label': 'هفته 4', 'paid': 7000000, 'unpaid': 800000}
            ]

        return jsonify({
            'success': True,
            'data': chart_data,
            'period': period
        })

    except Exception as e:
        logger.error(f"Error in chart data: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ============================================================
# تست دیتابیس
# ============================================================

@reports_bp.route('/db-test', methods=['GET'])
def db_test():
    try:
        session = SessionLocal()
        result = session.execute("SELECT 1 AS test")
        row = result.fetchone()
        session.close()
        return jsonify({
            'success': True,
            'data': {'test': row.test if row else None}
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================
# لیست Routeها
# ============================================================

@reports_bp.route('/routes', methods=['GET'])
def list_routes():
    try:
        routes = []
        for rule in current_app.url_map.iter_rules():
            routes.append({
                'endpoint': rule.endpoint,
                'methods': list(rule.methods),
                'path': str(rule)
            })
        return jsonify({
            'success': True,
            'routes': routes
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500