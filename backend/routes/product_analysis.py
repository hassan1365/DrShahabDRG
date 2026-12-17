from flask import Blueprint, request, jsonify
from database import SessionLocal
from models.fac_heder import FacHeder
from models.fac_radif import FacRadif
from models.kala import Kala
from models.sazeman import Sazeman
from models.users import Users
from models.mojodi import Mojodi
from models.fac_heder_buy import FacHederBuy
from models.fac_radif_buy import FacRadifBuy
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_

product_analysis_bp = Blueprint('product_analysis', __name__, url_prefix='/api/product')

# ─── تبدیل تاریخ شمسی ───
SHAMSI_MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
                 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']


def shamsi_to_parts(date_int):
    """تاریخ شمسی رو به سال، ماه، روز تقسیم میکنه"""
    if not date_int:
        return None, None, None
    date_str = str(date_int)
    if len(date_str) == 8:
        return int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8])
    return None, None, None


def get_shamsi_month_name(date_int):
    """نام ماه شمسی رو برمیگردونه"""
    if date_int:
        _, month, _ = shamsi_to_parts(date_int)
        if month and 1 <= month <= 12:
            return SHAMSI_MONTHS[month - 1]
    return None


def get_shamsi_year(date_int):
    """سال شمسی رو برمیگردونه"""
    if date_int:
        year, _, _ = shamsi_to_parts(date_int)
        return year
    return None


def get_shamsi_month_num(date_int):
    """شماره ماه شمسی رو برمیگردونه (1-12)"""
    if date_int:
        _, month, _ = shamsi_to_parts(date_int)
        return month
    return None


def convert_date(date_int):
    """تبدیل تاریخ شمسی به فرمت 1405/01/01"""
    if date_int:
        date_str = str(date_int)
        if len(date_str) == 8:
            return f"{date_str[:4]}/{date_str[4:6]}/{date_str[6:8]}"
        return date_str
    return None


def get_month_range(month_num, year):
    """تاریخ شروع و پایان یک ماه شمسی رو برمیگردونه"""
    if month_num == 12:
        start = int(f"{year}{month_num:02d}01")
        end = int(f"{year + 1}0101")
    else:
        start = int(f"{year}{month_num:02d}01")
        end = int(f"{year}{month_num + 1:02d}01")
    return start, end


# ─── جستجوی محصول ───
@product_analysis_bp.route('/search', methods=['GET'])
def search_products():
    q = request.args.get('q', '')
    limit = request.args.get('limit', 20, type=int)

    session = SessionLocal()
    try:
        query = session.query(Kala)
        if q:
            query = query.filter(
                (Kala.FaName.like(f'%{q}%')) |
                (Kala.Code.like(f'%{q}%')) |
                (Kala.EnName.like(f'%{q}%'))
            )

        results = query.limit(limit).all()

        return jsonify({
            'success': True,
            'data': [{
                'Code': d.Code,
                'FaName': d.FaName,
                'EnName': d.EnName,
                'Mojodi': d.Mojodi or 0,
                'Price': float(d.Price) if d.Price else 0,
                'CodeGroup': d.CodeGroup
            } for d in results]
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ─── تحلیل اصلی ───
@product_analysis_bp.route('/analysis', methods=['GET'])
def get_product_analysis():
    product_code = request.args.get('code', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')

    if not product_code:
        return jsonify({
            'success': False,
            'message': 'کد محصول را وارد کنید'
        }), 400

    session = SessionLocal()
    try:
        # ─── اطلاعات محصول ───
        product = session.query(Kala).filter(Kala.Code == product_code).first()
        if not product:
            return jsonify({
                'success': False,
                'message': 'محصول یافت نشد'
            }), 404

        # ─── تبدیل تاریخ ───
        date_from_int = None
        date_to_int = None
        if date_from:
            date_from_int = int(date_from.replace('/', ''))
        if date_to:
            date_to_int = int(date_to.replace('/', ''))

        # ─── دریافت همه ماه‌های بین دو تاریخ ───
        months_list = get_months_between(date_from_int, date_to_int)

        # ─── تحلیل فروش ماهانه ───
        monthly_sales = []
        monthly_purchases = []

        for year, month in months_list:
            # فروش ماه
            sales_data = get_month_sales(session, product_code, year, month, date_from_int, date_to_int)
            monthly_sales.append(sales_data)

            # خرید ماه
            purchase_data = get_month_purchases(session, product_code, year, month, date_from_int, date_to_int)
            monthly_purchases.append(purchase_data)

        # ─── آمار کلی ───
        total_sales = sum(m['quantity'] for m in monthly_sales)
        total_sales_amount = sum(m['amount'] for m in monthly_sales)
        total_purchases = sum(m['quantity'] for m in monthly_purchases)
        total_purchase_amount = sum(m['amount'] for m in monthly_purchases)

        avg_sale = total_sales_amount / total_sales if total_sales > 0 else 0
        avg_purchase = total_purchase_amount / total_purchases if total_purchases > 0 else 0

        # ─── پیش‌بینی فروش ───
        forecast = calculate_forecast(monthly_sales)

        # ─── موجودی انبارها ───
        stocks = session.query(Mojodi).filter(Mojodi.Code == product_code).all()

        # ─── تحلیل بیمه ───
        insurance_data = get_insurance_analysis(session, product_code, date_from_int, date_to_int)

        result = {
            'product': {
                'Code': product.Code,
                'FaName': product.FaName,
                'EnName': product.EnName,
                'Price': float(product.Price) if product.Price else 0,
                'CodeGroup': product.CodeGroup,
                'Mojodi': product.Mojodi or 0
            },
            'monthly_data': {
                'sales': monthly_sales,
                'purchases': monthly_purchases
            },
            'summary': {
                'total_sales': total_sales,
                'total_sales_amount': total_sales_amount,
                'avg_sale_price': avg_sale,
                'total_purchases': total_purchases,
                'total_purchase_amount': total_purchase_amount,
                'avg_purchase_price': avg_purchase,
                'current_stock': sum(s.Mojodi or 0 for s in stocks),
                'profit_margin': avg_sale - avg_purchase,
                'profit_percent': ((avg_sale - avg_purchase) / avg_purchase * 100) if avg_purchase > 0 else 0
            },
            'forecast': forecast,
            'stock': [{'anb_code': s.AnbCode, 'stock': s.Mojodi or 0} for s in stocks] if stocks else [
                {'anb_code': 'بدون انبار', 'stock': 0}],
            'insurance': insurance_data
        }

        return jsonify({
            'success': True,
            'data': result
        })

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# ─── دریافت لیست ماه‌های بین دو تاریخ ───
def get_months_between(date_from, date_to):
    """لیست تمام ماه‌های بین دو تاریخ شمسی رو برمیگردونه"""
    if not date_from and not date_to:
        # ۱۲ ماه اخیر
        now = datetime.now()
        # تاریخ شمسی تقریبی (سال - 621)
        year = now.year - 621
        month = now.month
        # برای سادگی، از ماه جاری شروع میکنیم
        months = []
        for i in range(11, -1, -1):
            m = month - i
            y = year
            if m <= 0:
                m += 12
                y -= 1
            months.append((y, m))
        return months

    # از تاریخ‌های داده شده
    if date_from and date_to:
        from_year, from_month, _ = shamsi_to_parts(date_from)
        to_year, to_month, _ = shamsi_to_parts(date_to)

        if not from_year or not to_year:
            return []

        months = []
        for y in range(from_year, to_year + 1):
            start_m = from_month if y == from_year else 1
            end_m = to_month if y == to_year else 12
            for m in range(start_m, end_m + 1):
                months.append((y, m))
        return months

    # فقط از تاریخ یا فقط تا تاریخ
    if date_from:
        year, month, _ = shamsi_to_parts(date_from)
        return [(year, month)]

    return []


# ─── تحلیل فروش یک ماه ───
def get_month_sales(session, product_code, year, month, date_from, date_to):
    start_date, end_date = get_month_range(month, year)

    query = session.query(
        func.sum(FacRadif.Ted).label('total_qty'),
        func.sum(FacRadif.JamRadif).label('total_amount'),
        func.avg(FacRadif.Gh).label('avg_price'),
        func.count(FacRadif.CodeRadifFac).label('sale_count')
    ).join(
        FacHeder, FacRadif.CodeFacHeder == FacHeder.CodeFacHeder
    ).filter(
        FacRadif.Code == product_code,
        FacRadif.State == 0,
        FacHeder.State == '0',
        FacHeder.DateFac >= start_date,
        FacHeder.DateFac < end_date
    )

    if date_from:
        query = query.filter(FacHeder.DateFac >= date_from)
    if date_to:
        query = query.filter(FacHeder.DateFac <= date_to)

    row = query.first()

    return {
        'month': SHAMSI_MONTHS[month - 1],
        'year': year,
        'month_num': month,
        'quantity': row.total_qty or 0,
        'amount': float(row.total_amount) if row.total_amount else 0,
        'avg_price': float(row.avg_price) if row.avg_price else 0,
        'sale_count': row.sale_count or 0
    }


# ─── تحلیل خرید یک ماه ───
def get_month_purchases(session, product_code, year, month, date_from, date_to):
    start_date, end_date = get_month_range(month, year)

    query = session.query(
        func.sum(FacRadifBuy.Ted).label('total_qty'),
        func.sum(FacRadifBuy.JamRadif).label('total_amount'),
        func.avg(FacRadifBuy.GhKarid).label('avg_price'),
        func.count(FacRadifBuy.Id).label('purchase_count')
    ).join(
        FacHederBuy, FacRadifBuy.Filter == FacHederBuy.idf
    ).filter(
        FacRadifBuy.KalaCode == product_code,
        FacHederBuy.State == 1,
        FacHederBuy.Date_Fac >= start_date,
        FacHederBuy.Date_Fac < end_date
    )

    # شرط‌های خرید: Filter=-1 (موجودی اول دوره) یا State=21
    query = query.filter(
        or_(
            FacRadifBuy.Filter == -1,
            FacRadifBuy.State == 21
        )
    )

    if date_from:
        query = query.filter(FacHederBuy.Date_Fac >= date_from)
    if date_to:
        query = query.filter(FacHederBuy.Date_Fac <= date_to)

    row = query.first()

    return {
        'month': SHAMSI_MONTHS[month - 1],
        'year': year,
        'month_num': month,
        'quantity': row.total_qty or 0,
        'amount': float(row.total_amount) if row.total_amount else 0,
        'avg_price': float(row.avg_price) if row.avg_price else 0,
        'purchase_count': row.purchase_count or 0
    }


# ─── پیش‌بینی فروش ───
def calculate_forecast(monthly_sales):
    if not monthly_sales or len(monthly_sales) < 2:
        return {
            'next_month_forecast': 0,
            'avg_monthly_sales': 0,
            'trend': 'stable',
            'trend_persian': 'ثابت',
            'confidence': 'low',
            'confidence_persian': 'پایین'
        }

    # حذف ماه‌های با فروش صفر
    valid_months = [m for m in monthly_sales if m['quantity'] > 0]
    if not valid_months:
        return {
            'next_month_forecast': 0,
            'avg_monthly_sales': 0,
            'trend': 'stable',
            'trend_persian': 'ثابت',
            'confidence': 'low',
            'confidence_persian': 'پایین'
        }

    total_qty = sum(m['quantity'] for m in valid_months)
    avg_qty = total_qty / len(valid_months)

    # روند از ۳ ماه اخیر
    last_3 = valid_months[-3:] if len(valid_months) >= 3 else valid_months
    trend = 0
    for i in range(1, len(last_3)):
        if last_3[i]['quantity'] > last_3[i - 1]['quantity']:
            trend += 1
        elif last_3[i]['quantity'] < last_3[i - 1]['quantity']:
            trend -= 1

    if trend > 0:
        trend_persian = 'صعودی'
        confidence_persian = 'بالا'
        next_month = avg_qty * 1.1
    elif trend < 0:
        trend_persian = 'نزولی'
        confidence_persian = 'متوسط'
        next_month = avg_qty * 0.9
    else:
        trend_persian = 'ثابت'
        confidence_persian = 'متوسط'
        next_month = avg_qty

    return {
        'next_month_forecast': int(next_month),
        'avg_monthly_sales': int(avg_qty),
        'trend': 'stable',
        'trend_persian': trend_persian,
        'confidence': 'medium',
        'confidence_persian': confidence_persian
    }


# ─── تحلیل بیمه ───
def get_insurance_analysis(session, product_code, date_from, date_to):
    query = session.query(
        Sazeman.Sazeman,
        func.count(FacRadif.CodeRadifFac).label('sale_count'),
        func.sum(FacRadif.Ted).label('total_quantity'),
        func.sum(FacRadif.JamRadif).label('total_amount'),
        func.sum(FacHeder.SahmSazeman).label('insurance_amount'),
        func.sum(FacHeder.SahmBimar).label('patient_amount'),
        func.sum(FacHeder.Takhfif).label('discount_amount')
    ).join(
        FacHeder, FacRadif.CodeFacHeder == FacHeder.CodeFacHeder
    ).outerjoin(
        Sazeman, FacHeder.CodeSazeMan == Sazeman.CodeSazeMan
    ).filter(
        FacRadif.Code == product_code,
        FacRadif.State == 0,
        FacHeder.State == '0'
    )

    if date_from:
        query = query.filter(FacHeder.DateFac >= date_from)
    if date_to:
        query = query.filter(FacHeder.DateFac <= date_to)

    query = query.group_by(Sazeman.Sazeman)
    results = query.all()

    return [{
        'insurance_name': row.Sazeman or 'آزاد',
        'sale_count': row.sale_count or 0,
        'total_quantity': row.total_quantity or 0,
        'total_amount': float(row.total_amount) if row.total_amount else 0,
        'insurance_amount': float(row.insurance_amount) if row.insurance_amount else 0,
        'patient_amount': float(row.patient_amount) if row.patient_amount else 0,
        'discount_amount': float(row.discount_amount) if row.discount_amount else 0
    } for row in results]


# ─── جزئیات روزانه یک ماه ───
@product_analysis_bp.route('/daily-detail', methods=['GET'])
def get_daily_detail():
    product_code = request.args.get('code', '')
    month_name = request.args.get('month', '')
    year = request.args.get('year', '')

    if not product_code or not month_name:
        return jsonify({
            'success': False,
            'message': 'کد محصول و ماه را وارد کنید'
        }), 400

    # پیدا کردن شماره ماه
    month_num = None
    for i, name in enumerate(SHAMSI_MONTHS, 1):
        if name == month_name:
            month_num = i
            break

    if not month_num:
        return jsonify({
            'success': False,
            'message': 'ماه نامعتبر'
        }), 400

    session = SessionLocal()
    try:
        year_int = int(year)
        start_date, end_date = get_month_range(month_num, year_int)

        # فروش روزانه
        sales_daily = session.query(
            FacHeder.DateFac,
            func.sum(FacRadif.Ted).label('qty'),
            func.sum(FacRadif.JamRadif).label('amount'),
            func.avg(FacRadif.Gh).label('avg_price'),
            func.count(FacRadif.CodeRadifFac).label('sale_count')
        ).join(
            FacHeder, FacRadif.CodeFacHeder == FacHeder.CodeFacHeder
        ).filter(
            FacRadif.Code == product_code,
            FacRadif.State == 0,
            FacHeder.State == '0',
            FacHeder.DateFac >= start_date,
            FacHeder.DateFac < end_date
        ).group_by(FacHeder.DateFac).order_by(FacHeder.DateFac).all()

        # خرید روزانه
        purchase_daily = session.query(
            FacHederBuy.Date_Fac,
            func.sum(FacRadifBuy.Ted).label('qty'),
            func.sum(FacRadifBuy.JamRadif).label('amount'),
            func.avg(FacRadifBuy.GhKarid).label('avg_price'),
            func.count(FacRadifBuy.Id).label('purchase_count')
        ).join(
            FacHederBuy, FacRadifBuy.Filter == FacHederBuy.idf
        ).filter(
            FacRadifBuy.KalaCode == product_code,
            FacHederBuy.State == 1,
            FacHederBuy.Date_Fac >= start_date,
            FacHederBuy.Date_Fac < end_date
        ).filter(
            or_(
                FacRadifBuy.Filter == -1,
                FacRadifBuy.State == 21
            )
        ).group_by(FacHederBuy.Date_Fac).order_by(FacHederBuy.Date_Fac).all()

        # ترکیب داده‌ها
        sales_dict = {}
        for row in sales_daily:
            sales_dict[row.DateFac] = {
                'qty': row.qty or 0,
                'amount': float(row.amount) if row.amount else 0,
                'avg_price': float(row.avg_price) if row.avg_price else 0,
                'count': row.sale_count or 0
            }

        purchase_dict = {}
        for row in purchase_daily:
            purchase_dict[row.Date_Fac] = {
                'qty': row.qty or 0,
                'amount': float(row.amount) if row.amount else 0,
                'avg_price': float(row.avg_price) if row.avg_price else 0,
                'count': row.purchase_count or 0
            }

        # همه تاریخ‌ها
        all_dates = set(sales_dict.keys()) | set(purchase_dict.keys())

        daily_data = []
        for d in sorted(all_dates):
            daily_data.append({
                'date': convert_date(d),
                'date_int': d,
                'sales': sales_dict.get(d, {'qty': 0, 'amount': 0, 'avg_price': 0, 'count': 0}),
                'purchases': purchase_dict.get(d, {'qty': 0, 'amount': 0, 'avg_price': 0, 'count': 0})
            })

        # آمار ماه
        total_sales_qty = sum(d['sales']['qty'] for d in daily_data)
        total_sales_amount = sum(d['sales']['amount'] for d in daily_data)
        total_purchase_qty = sum(d['purchases']['qty'] for d in daily_data)
        total_purchase_amount = sum(d['purchases']['amount'] for d in daily_data)

        avg_sale_price = total_sales_amount / total_sales_qty if total_sales_qty > 0 else 0
        avg_purchase_price = total_purchase_amount / total_purchase_qty if total_purchase_qty > 0 else 0

        return jsonify({
            'success': True,
            'data': {
                'month': month_name,
                'year': year,
                'daily': daily_data,
                'summary': {
                    'total_sales_qty': total_sales_qty,
                    'total_sales_amount': total_sales_amount,
                    'avg_sale_price': avg_sale_price,
                    'total_purchase_qty': total_purchase_qty,
                    'total_purchase_amount': total_purchase_amount,
                    'avg_purchase_price': avg_purchase_price,
                    'active_days': len(daily_data)
                }
            }
        })

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()