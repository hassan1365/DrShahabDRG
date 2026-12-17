from flask import Blueprint, request, jsonify
from sqlalchemy import func
from database import SessionLocal
from models.fac_heder import FacHeder
from models.fac_radif import FacRadif
from models.kala import Kala

invoices_bp = Blueprint('invoices', __name__, url_prefix='/api/invoices')


# دریافت فاکتور با شماره
@invoices_bp.route('/<sh_noskhe>', methods=['GET'])
def get_invoice(sh_noskhe):
    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.Sh_Noskhe == sh_noskhe
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'فاکتور یافت نشد'
            }), 404

        # دریافت ردیف‌ها
        items = session.query(FacRadif).filter(
            FacRadif.CodeFacHeder == header.CodeFacHeder
        ).all()

        # دریافت اطلاعات داروها
        drug_codes = [item.Code for item in items if item.Code]
        drugs = {}
        if drug_codes:
            drug_list = session.query(Kala).filter(
                Kala.Code.in_(drug_codes)
            ).all()
            drugs = {d.Code: d.to_dict() for d in drug_list}

        result = {
            'header': header.to_dict(),
            'items': [item.to_dict() for item in items],
            'drugs': drugs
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


# دریافت فاکتور تصادفی (کدی که گفتی)
@invoices_bp.route('/random', methods=['GET'])
def get_random_invoice():
    """دریافت یک فاکتور تصادفی"""
    session = SessionLocal()
    try:
        # در SQL Server به جای random() از NEWID() استفاده میکنیم
        header = session.query(FacHeder).order_by(
            func.newid()  # ← اینجا رو عوض کنید
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'هیچ فاکتوری یافت نشد'
            }), 404

        return jsonify({
            'success': True,
            'data': header.to_dict()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# جستجوی فاکتورها
@invoices_bp.route('/search', methods=['GET'])
def search_invoices():
    search_term = request.args.get('q', '')
    limit = request.args.get('limit', 50, type=int)

    session = SessionLocal()
    try:
        query = session.query(FacHeder)
        if search_term:
            query = query.filter(
                (FacHeder.Sh_Noskhe.like(f'%{search_term}%')) |
                (FacHeder.BimarName.like(f'%{search_term}%'))
            )

        results = query.order_by(
            FacHeder.CodeFacHeder.desc()
        ).limit(limit).all()

        return jsonify({
            'success': True,
            'data': [h.to_dict() for h in results]
        })
    finally:
        session.close()


# بروزرسانی وضعیت فاکتور
@invoices_bp.route('/<sh_noskhe>/status', methods=['PUT'])
def update_status(sh_noskhe):
    data = request.json
    status = data.get('status')

    if status is None:
        return jsonify({
            'success': False,
            'message': 'وضعیت مشخص نشده'
        }), 400

    session = SessionLocal()
    try:
        header = session.query(FacHeder).filter(
            FacHeder.Sh_Noskhe == sh_noskhe
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'فاکتور یافت نشد'
            }), 404

        header.State = status
        if status == 2:  # تایید نهایی
            header.Taeed = True
            header.SabtShod = True
            header.Date_Sabt = func.now()

        session.commit()

        return jsonify({
            'success': True,
            'message': 'وضعیت فاکتور بروزرسانی شد'
        })
    except Exception as e:
        session.rollback()
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()