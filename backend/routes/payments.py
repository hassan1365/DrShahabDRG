# backend/routes/payments.py

from flask import Blueprint, request, jsonify
from database import get_connection
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

payments_bp = Blueprint(
    'payments',
    __name__,
    url_prefix='/api/payments'
)


# ============================================================
# ابزارها
# ============================================================

def get_today_shamsi():
    """دریافت تاریخ امروز به صورت YYYYMMDD شمسی."""

    now = datetime.now()

    gy = now.year
    gm = now.month
    gd = now.day

    gdm = [
        0, 31, 59, 90, 120, 151,
        181, 212, 243, 273, 304, 334
    ]

    jdm = [
        0, 31, 31, 31, 31, 31,
        30, 30, 30, 30, 30, 29
    ]

    gy2 = gy + 1 if gm > 2 else gy

    days = (
        355666
        + 365 * gy
        + (gy2 + 3) // 4
        - (gy2 + 99) // 100
        + (gy2 + 399) // 400
        + gd
        + gdm[gm - 1]
    )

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

    return int(
        f"{jy}{jm + 1:02d}{days + 1:02d}"
    )


def safe_float(value):
    if value is None:
        return 0.0

    try:
        return float(value)
    except Exception:
        return 0.0


def normalize_payment_type(value):
    try:
        return int(value)
    except Exception:
        return 0


def payment_type_name(payment_type):
    names = {
        1: 'پرداخت با کارت',
        2: 'پرداخت نقدی',
        3: 'واریز به کارت ملت',
        4: 'صفر کردن بدهی'
    }

    return names.get(
        payment_type,
        'نامشخص'
    )


def is_bank_payment(payment_type):
    """
    پرداخت‌هایی که باید در MablaghBaKart ثبت شوند.
    """

    return payment_type in (1, 3)


# ============================================================
# ثبت پرداخت یک فاکتور
# ============================================================

@payments_bp.route('/register', methods=['POST'])
def register_payment():

    conn = None
    cursor = None
    triggers_disabled = False

    try:

        data = request.get_json(
            silent=True
        ) or {}

        sh_noskhe = data.get(
            'sh_noskhe'
        )

        amount = safe_float(
            data.get('amount', 0)
        )

        payment_type = normalize_payment_type(
            data.get('payment_type')
        )

        description = str(
            data.get('description') or ''
        ).strip()

        # ----------------------------------------------------
        # اعتبارسنجی
        # ----------------------------------------------------

        if not sh_noskhe:
            return jsonify({
                'success': False,
                'message': 'شماره فاکتور الزامی است'
            }), 400

        if amount <= 0:
            return jsonify({
                'success': False,
                'message': 'مبلغ پرداخت باید بیشتر از صفر باشد'
            }), 400

        if payment_type not in (1, 2, 3, 4):
            return jsonify({
                'success': False,
                'message': 'نوع پرداخت نامعتبر است'
            }), 400

        # ----------------------------------------------------
        # اتصال
        # ----------------------------------------------------

        conn = get_connection()
        cursor = conn.cursor()

        # ----------------------------------------------------
        # فاکتور
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT
                Sh_Noskhe,
                JamKolNoskhe,
                EzafeDaryafty,
                HaghFani,
                JamKolPardakht
            FROM [Drug].[dbo].[FacHeder]
            WHERE Sh_Noskhe = ?
            """,
            (sh_noskhe,)
        )

        fac = cursor.fetchone()

        if not fac:

            return jsonify({
                'success': False,
                'message':
                    f'فاکتور شماره {sh_noskhe} یافت نشد'
            }), 404

        total_invoice = (
            safe_float(fac[1])
            + safe_float(fac[2])
            + safe_float(fac[3])
        )

        # ----------------------------------------------------
        # پرداخت‌های قبلی
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT
                ISNULL(SUM(
                    CASE
                        WHEN State = 1
                        THEN Mablagh
                        ELSE 0
                    END
                ), 0) AS TotalPaid,

                ISNULL(SUM(
                    CASE
                        WHEN State = 1
                        THEN MablaghBaKart
                        ELSE 0
                    END
                ), 0) AS TotalBank,

                ISNULL(SUM(
                    CASE
                        WHEN State = 1
                        THEN Mablagh - ISNULL(MablaghBaKart, 0)
                        ELSE 0
                    END
                ), 0) AS TotalCash

            FROM [Drug].[dbo].[Sandogh]

            WHERE Sh_Noskhe = ?
            """,
            (sh_noskhe,)
        )

        payment_info = cursor.fetchone()

        old_paid = safe_float(
            payment_info[0]
        )

        old_bank = safe_float(
            payment_info[1]
        )

        old_cash = safe_float(
            payment_info[2]
        )

        remain_before = (
            total_invoice - old_paid
        )

        # ----------------------------------------------------
        # جلوگیری از پرداخت بیشتر از مانده
        #
        # اگر فاکتور قبلاً تسویه شده، مبلغ جدید را قبول نمی‌کنیم.
        # این کار جلوی خراب شدن حساب فاکتور را می‌گیرد.
        # ----------------------------------------------------

        if remain_before <= 0:

            return jsonify({
                'success': False,
                'message':
                    'این فاکتور قبلاً تسویه شده و مانده قابل پرداخت ندارد',
                'data': {
                    'sh_noskhe': sh_noskhe,
                    'total_invoice': total_invoice,
                    'total_paid': old_paid,
                    'remain_amount': 0
                }
            }), 400

        # ----------------------------------------------------
        # جلوگیری از پرداخت بیشتر از مانده
        # ----------------------------------------------------

        if amount > remain_before:

            return jsonify({
                'success': False,
                'message':
                    f'مبلغ پرداخت نمی‌تواند بیشتر از مانده باشد. '
                    f'مانده: {remain_before:,.0f} ریال',
                'data': {
                    'sh_noskhe': sh_noskhe,
                    'remain_amount': remain_before
                }
            }), 400

        # ----------------------------------------------------
        # نوع پرداخت
        # ----------------------------------------------------

        bank_amount = (
            amount
            if is_bank_payment(payment_type)
            else 0
        )

        cash_amount = (
            amount - bank_amount
        )

        now = datetime.now()

        date_daryaft = get_today_shamsi()

        time_sandogh = now.strftime(
            '%H:%M:%S'
        )

        # ----------------------------------------------------
        # غیرفعال کردن Trigger
        # ----------------------------------------------------

        cursor.execute(
            """
            DISABLE TRIGGER
            trg_Sandogh_insert
            ON [Drug].[dbo].[Sandogh]
            """
        )

        cursor.execute(
            """
            DISABLE TRIGGER
            trg_FachederLog_Update
            ON [Drug].[dbo].[FacHeder]
            """
        )

        triggers_disabled = True

        # ----------------------------------------------------
        # درج پرداخت
        #
        # مهم:
        # پرداخت بانکی:
        # Mablagh       = amount
        # MablaghBaKart = amount
        #
        # پرداخت نقدی:
        # Mablagh       = amount
        # MablaghBaKart = 0
        # ----------------------------------------------------

        insert_query = """
            INSERT INTO [Drug].[dbo].[Sandogh] (
                Sh_Noskhe,
                JamKolPardakht,
                Mablagh,
                UserId,
                KheyrieCode,
                CodeMasolFani,
                State,
                DateDaryaft,
                TimeSandogh,
                NskCode,
                MablaghBaKart,
                CodeMasolFani2,
                vip,
                GiftBox,
                NotTakhfif,
                Toziht,
                sanad_no,
                rang,
                NoePardakht
            )
            VALUES (
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?,
                ?
            )
        """

        description_final = (
            description
            if description
            else payment_type_name(payment_type)
        )

        cursor.execute(
            insert_query,
            (
                sh_noskhe,

                amount,

                amount,

                2,

                0,

                0,

                1,

                date_daryaft,

                time_sandogh,

                0,

                # ⭐ مهم‌ترین تغییر
                bank_amount,

                None,

                None,

                None,

                None,

                description_final,

                None,

                None,

                payment_type
            )
        )

        # ----------------------------------------------------
        # محاسبه مجدد کل پرداخت
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT
                ISNULL(SUM(Mablagh), 0)
            FROM [Drug].[dbo].[Sandogh]
            WHERE
                Sh_Noskhe = ?
                AND State = 1
            """,
            (sh_noskhe,)
        )

        total_paid = safe_float(
            cursor.fetchone()[0]
        )

        # ----------------------------------------------------
        # بروزرسانی فاکتور
        # ----------------------------------------------------

        cursor.execute(
            """
            UPDATE [Drug].[dbo].[FacHeder]
            SET JamKolPardakht = ?
            WHERE Sh_Noskhe = ?
            """,
            (
                total_paid,
                sh_noskhe
            )
        )

        # ----------------------------------------------------
        # Commit
        # ----------------------------------------------------

        conn.commit()

        remain_after = (
            total_invoice - total_paid
        )

        if remain_after < 0:
            remain_after = 0

        result = {

            'success': True,

            'message':
                f'✅ {payment_type_name(payment_type)} '
                f'با موفقیت ثبت شد',

            'data': {

                'sh_noskhe':
                    sh_noskhe,

                'amount':
                    amount,

                'payment_type':
                    payment_type,

                'payment_type_name':
                    payment_type_name(
                        payment_type
                    ),

                'bank_amount':
                    bank_amount,

                'cash_amount':
                    cash_amount,

                'total_invoice':
                    total_invoice,

                'old_paid':
                    old_paid,

                'total_paid':
                    total_paid,

                'old_bank':
                    old_bank,

                'new_bank':
                    old_bank + bank_amount,

                'old_cash':
                    old_cash,

                'new_cash':
                    old_cash + cash_amount,

                'remain_amount':
                    remain_after
            }
        }

        return jsonify(result)

    except Exception as e:

        if conn is not None:

            try:
                conn.rollback()
            except Exception:
                pass

        logger.exception(
            'Error in register_payment'
        )

        return jsonify({
            'success': False,
            'message':
                f'خطا در ثبت پرداخت: {str(e)}'
        }), 500

    finally:

        # ----------------------------------------------------
        # فعال کردن Triggerها
        # ----------------------------------------------------

        if cursor is not None and triggers_disabled:

            try:
                cursor.execute(
                    """
                    ENABLE TRIGGER
                    trg_Sandogh_insert
                    ON [Drug].[dbo].[Sandogh]
                    """
                )

                cursor.execute(
                    """
                    ENABLE TRIGGER
                    trg_FachederLog_Update
                    ON [Drug].[dbo].[FacHeder]
                    """
                )

                conn.commit()

            except Exception:

                logger.exception(
                    'Error enabling triggers'
                )

        if cursor is not None:

            try:
                cursor.close()
            except Exception:
                pass

        if conn is not None:

            try:
                conn.close()
            except Exception:
                pass


# ============================================================
# تسویه گروهی
# ============================================================

@payments_bp.route('/bulk', methods=['POST'])
def bulk_payment():

    conn = None
    cursor = None
    triggers_disabled = False

    try:

        data = request.get_json(
            silent=True
        ) or {}

        sh_noskhe_list = data.get(
            'sh_noskhe_list',
            []
        )

        payment_type = normalize_payment_type(
            data.get(
                'payment_type',
                4
            )
        )

        description = str(
            data.get(
                'description',
                'تسویه فاکتور'
            )
        ).strip()

        if not sh_noskhe_list:

            return jsonify({
                'success': False,
                'message':
                    'هیچ فاکتوری انتخاب نشده است'
            }), 400

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            DISABLE TRIGGER
            trg_Sandogh_insert
            ON [Drug].[dbo].[Sandogh]
            """
        )

        cursor.execute(
            """
            DISABLE TRIGGER
            trg_FachederLog_Update
            ON [Drug].[dbo].[FacHeder]
            """
        )

        triggers_disabled = True

        results = []
        success_count = 0

        for sh_noskhe in sh_noskhe_list:

            cursor.execute(
                """
                SELECT
                    JamKolNoskhe,
                    EzafeDaryafty,
                    HaghFani
                FROM [Drug].[dbo].[FacHeder]
                WHERE Sh_Noskhe = ?
                """,
                (sh_noskhe,)
            )

            fac = cursor.fetchone()

            if not fac:
                results.append({
                    'sh_noskhe': sh_noskhe,
                    'status': 'not_found'
                })
                continue

            total_invoice = (
                safe_float(fac[0])
                + safe_float(fac[1])
                + safe_float(fac[2])
            )

            cursor.execute(
                """
                SELECT
                    ISNULL(SUM(Mablagh), 0)
                FROM [Drug].[dbo].[Sandogh]
                WHERE
                    Sh_Noskhe = ?
                    AND State = 1
                """,
                (sh_noskhe,)
            )

            old_paid = safe_float(
                cursor.fetchone()[0]
            )

            remain = (
                total_invoice - old_paid
            )

            if remain <= 0:

                results.append({
                    'sh_noskhe': sh_noskhe,
                    'status': 'already_paid',
                    'amount': 0
                })

                continue

            bank_amount = (
                remain
                if is_bank_payment(payment_type)
                else 0
            )

            now = datetime.now()

            cursor.execute(
                """
                INSERT INTO [Drug].[dbo].[Sandogh] (
                    Sh_Noskhe,
                    JamKolPardakht,
                    Mablagh,
                    UserId,
                    KheyrieCode,
                    CodeMasolFani,
                    State,
                    DateDaryaft,
                    TimeSandogh,
                    NskCode,
                    MablaghBaKart,
                    CodeMasolFani2,
                    vip,
                    GiftBox,
                    NotTakhfif,
                    Toziht,
                    sanad_no,
                    rang,
                    NoePardakht
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    sh_noskhe,
                    remain,
                    remain,
                    2,
                    0,
                    0,
                    1,
                    get_today_shamsi(),
                    now.strftime('%H:%M:%S'),
                    0,
                    bank_amount,
                    None,
                    None,
                    None,
                    None,
                    description,
                    None,
                    None,
                    payment_type
                )
            )

            new_total = (
                old_paid + remain
            )

            cursor.execute(
                """
                UPDATE [Drug].[dbo].[FacHeder]
                SET JamKolPardakht = ?
                WHERE Sh_Noskhe = ?
                """,
                (
                    new_total,
                    sh_noskhe
                )
            )

            results.append({
                'sh_noskhe': sh_noskhe,
                'status': 'success',
                'amount': remain,
                'bank_amount': bank_amount
            })

            success_count += 1

        conn.commit()

        return jsonify({
            'success': True,
            'message':
                f'✅ {success_count} فاکتور تسویه شد',
            'data': results
        })

    except Exception as e:

        if conn is not None:

            try:
                conn.rollback()
            except Exception:
                pass

        logger.exception(
            'Error in bulk_payment'
        )

        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

    finally:

        if cursor is not None and triggers_disabled:

            try:

                cursor.execute(
                    """
                    ENABLE TRIGGER
                    trg_Sandogh_insert
                    ON [Drug].[dbo].[Sandogh]
                    """
                )

                cursor.execute(
                    """
                    ENABLE TRIGGER
                    trg_FachederLog_Update
                    ON [Drug].[dbo].[FacHeder]
                    """
                )

                conn.commit()

            except Exception:

                logger.exception(
                    'Error enabling triggers'
                )

        if cursor is not None:

            try:
                cursor.close()
            except Exception:
                pass

        if conn is not None:

            try:
                conn.close()
            except Exception:
                pass


# ============================================================
# انواع پرداخت
# ============================================================

@payments_bp.route('/types', methods=['GET'])
def get_payment_types():

    return jsonify({

        'success': True,

        'data': [

            {
                'id': 1,
                'name': 'پرداخت با کارت',
                'icon': '💳'
            },

            {
                'id': 2,
                'name': 'پرداخت نقدی',
                'icon': '💰'
            },

            {
                'id': 3,
                'name': 'واریز به کارت ملت',
                'icon': '🏦'
            },

            {
                'id': 4,
                'name': 'صفر کردن بدهی',
                'icon': '🔄'
            }

        ]

    })