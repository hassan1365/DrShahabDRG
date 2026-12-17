# backend/utils/helpers.py
# -*- coding: utf-8 -*-
"""
توابع کمکی مشترک بین ماژول‌های backend.

نکته‌ی مهم: قبلاً تبدیل تاریخ میلادی به شمسی در چند فایل جدا (reports.py و
payments.py) با یک فرمول ساده و نادرست پیاده‌سازی شده بود که باعث می‌شد
«تاریخ امروز» چند سال جابه‌جا محاسبه شود (مثلاً 1400 به‌جای سال جاری، یا
مقادیر نادرست در ثبت تسویه‌ها/پرداخت‌ها). این ماژول یک پیاده‌سازیِ صحیح و
استاندارد (الگوریتم jalaali) را در یک‌جا نگه می‌دارد تا همه‌ی بخش‌های
برنامه از همین یک نسخه‌ی درست استفاده کنند.
"""

from datetime import datetime


def _div(a, b):
    """تقسیم صحیح سازگار با اعداد منفی"""
    return a // b if (a >= 0) == (b >= 0) else -(-a // b)


def _mod(a, b):
    return a - _div(a, b) * b


def _g2d(gy, gm, gd):
    """تبدیل تاریخ میلادی به شماره روز ژولین (Julian Day Number)"""
    d = _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4) \
        + _div(153 * _mod(gm + 9, 12) + 2, 5) + gd - 34840408
    d = d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752
    return d


def _jal_cal(jy):
    """محاسبه‌ی سال کبیسه و روز شروع فروردین برای سال شمسی jy"""
    breaks = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
              1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178]
    gy2 = jy + 621
    leap_j = -14
    jp = breaks[0]
    jump = 0
    for i in range(1, len(breaks)):
        jm = breaks[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j = leap_j + _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j = leap_j + _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy2, 4) - _div((_div(gy2, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return leap, march


def gregorian_to_jalali(gy, gm, gd):
    """تبدیل دقیق تاریخ میلادی به شمسی؛ خروجی: (jy, jm, jd)"""
    jy = gy - 621
    leap, march = _jal_cal(jy)
    jdn1f = _g2d(gy, 3, march)
    jdn = _g2d(gy, gm, gd)
    k = jdn - jdn1f
    if k >= 0:
        if k <= 185:
            jm = 1 + _div(k, 31)
            jd = _mod(k, 31) + 1
            return jy, jm, jd
        else:
            k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    jm = 7 + _div(k, 30)
    jd = _mod(k, 30) + 1
    return jy, jm, jd


def get_today_shamsi():
    """تاریخ امروز به‌صورت عدد شمسی، مثل 14050530"""
    today = datetime.now()
    jy, jm, jd = gregorian_to_jalali(today.year, today.month, today.day)
    return int(f"{jy}{jm:02d}{jd:02d}")
