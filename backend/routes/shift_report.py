# backend/routes/shift_report.py
# -*- coding: utf-8 -*-
"""صورت جلسه صندوق (معادل گزارش Shif3Jam.fr3 در FastReport).

منطق SQL دقیقاً از trace همان گزارش برداشته شده است:
  - بازه‌ی زمانی: تاریخ شمسی (عدد ۸ رقمی مثل 14050631) + ساعت/دقیقه
  - فقط رکوردهای بدون کد خیریه (KheyrieCode = 0 یا NULL)
  - گروه‌بندی بر اساس کاربر و نوع (State)

فرمول‌های ستون‌ها (همان FastReport):
  MablaghKol  = جمع مبالغ مثبت            (کل فروش)
  MablaghMrj  = جمع مبالغ منفی            (برگشتی)
  Mablagh     = جمع همه‌ی مبالغ            (مانده فروش) = Kol + Mrj
  Mablaghbakart = جمع مبلغ کارت            (کارتی)
  Naghdi      = Mablagh - Mablaghbakart    (نقدی)
"""
import logging
from flask import Blueprint, request, jsonify
from database import get_connection

logger = logging.getLogger(__name__)

shift_report_bp = Blueprint('shift_report', __name__, url_prefix='/api/shift-report')

STATE_LABELS = {1: 'فروش', 2: 'بهداشتی', 3: 'گیاهی'}

_SQL = """
SELECT
    SUM(Mablagh)                                   AS Mablagh,
    SUM(Mablaghbakart)                             AS Mablaghbakart,
    SUM(CASE WHEN Mablagh < 0 THEN Mablagh END)    AS MablaghMrj,
    SUM(CASE WHEN Mablagh > 0 THEN Mablagh END)    AS MablaghKol,
    COUNT(*)                                       AS Ted,
    dbo.Fu_GetUserName(UserId) + N' کد ' + CAST(UserId AS varchar(4)) AS UserName,
    State
FROM dbo.Sandogh
WHERE TimeSandogh BETWEEN
        DATEADD(mi, ?, DATEADD(hour, ?, dbo.Shams2Milady(?)))
    AND DATEADD(mi, ?, DATEADD(hour, ?, dbo.Shams2Milady(?)))
  AND ISNULL(KheyrieCode, 0) {kheyrie_cond}
GROUP BY UserId, State
ORDER BY UserId, State
"""


def _num(v):
    """SUM روی هیچ ردیفی NULL می‌دهد؛ در FastReport صفر دیده می‌شد."""
    return float(v) if v is not None else 0.0


def _int_arg(name, default):
    raw = request.args.get(name)
    if raw in (None, ''):
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f'پارامتر {name} باید عدد باشد')


def _query(cursor, kheyrie_cond, p):
    cursor.execute(
        _SQL.format(kheyrie_cond=kheyrie_cond),
        p['minute_from'], p['hour_from'], p['date_from'],
        p['minute_to'], p['hour_to'], p['date_to'],
    )
    rows = []
    for r in cursor.fetchall():
        mablagh, card = _num(r[0]), _num(r[1])
        rows.append({
            'user': r[5],
            'state': r[6],
            'type': STATE_LABELS.get(r[6], 'نوع اشتباه'),
            'count': int(r[4] or 0),
            'total_sales': _num(r[3]),      # MablaghKol
            'returns': _num(r[2]),          # MablaghMrj (منفی)
            'net': mablagh,                 # Mablagh
            'card': card,                   # Mablaghbakart
            'cash': mablagh - card,         # نقدی
        })
    return rows


def _totals(rows):
    keys = ('count', 'total_sales', 'returns', 'net', 'card', 'cash')
    return {k: sum(r[k] for r in rows) for k in keys}


@shift_report_bp.route('', methods=['GET'])
def shift_report():
    """GET /api/shift-report?date_from=14050631&date_to=14050631
    اختیاری: hour_from=0 hour_to=24 minute_from=0 minute_to=0
    """
    try:
        date_from = _int_arg('date_from', None)
        date_to = _int_arg('date_to', date_from)
        if date_from is None:
            return jsonify({'success': False,
                            'message': 'date_from (تاریخ شمسی مثل 14050631) الزامی است'}), 400
        params = {
            'date_from': date_from,
            'date_to': date_to,
            'hour_from': _int_arg('hour_from', 0),
            'hour_to': _int_arg('hour_to', 24),
            'minute_from': _int_arg('minute_from', 0),
            'minute_to': _int_arg('minute_to', 0),
        }

        conn = get_connection()
        try:
            cur = conn.cursor()
            main_rows = _query(cur, '= 0', params)
            # ⚠️ فرض: دیتاست «ت» (تخفیفات) همین کوئری با KheyrieCode <> 0 است.
            # با SQL واقعی آن دیتاست تطبیق داده شود.
            discount_rows = _query(cur, '<> 0', params)
            cur.close()
        finally:
            conn.close()

        return jsonify({
            'success': True,
            'params': params,
            'rows': main_rows,
            'totals': _totals(main_rows),
            'discounts_assumed': {
                'rows': discount_rows,
                'total_amount': sum(r['net'] for r in discount_rows),
            },
        })
    except ValueError as e:
        return jsonify({'success': False, 'message': str(e)}), 400
    except Exception as e:
        logger.exception('❌ خطا در گزارش صورت جلسه صندوق')
        return jsonify({'success': False, 'message': str(e)}), 500
