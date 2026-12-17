from flask import Blueprint, request, jsonify
from database import SessionLocal
from models.kala import Kala

drugs_bp = Blueprint('drugs', __name__, url_prefix='/api/drugs')


# جستجوی دارو
@drugs_bp.route('/search', methods=['GET'])
def search_drugs():
    q = request.args.get('q', '')
    limit = request.args.get('limit', 20, type=int)

    session = SessionLocal()
    try:
        query = session.query(Kala)
        if q:
            query = query.filter(
                (Kala.FaName.like(f'%{q}%')) |
                (Kala.EnName.like(f'%{q}%')) |
                (Kala.Code.like(f'%{q}%')) |
                (Kala.Code2.like(f'%{q}%')) |
                (Kala.GenCode.like(f'%{q}%'))
            )

        results = query.limit(limit).all()

        return jsonify({
            'success': True,
            'data': [d.to_dict() for d in results]
        })
    finally:
        session.close()


# کاردکس موجودی (کدی که گفتی)
@drugs_bp.route('/cardex', methods=['GET'])
def get_cardex():
    """دریافت کاردکس موجودی"""
    q = request.args.get('q', '')
    filter_type = request.args.get('filter', 'all')

    session = SessionLocal()
    try:
        query = session.query(Kala)
        if q:
            query = query.filter(
                (Kala.FaName.like(f'%{q}%')) |
                (Kala.Code.like(f'%{q}%'))
            )

        drugs = query.all()

        # فیلتر بر اساس موجودی
        if filter_type == 'low':
            drugs = [d for d in drugs if (d.Mojodi or 0) < 10]
        elif filter_type == 'critical':
            drugs = [d for d in drugs if (d.Mojodi or 0) < 5]
        elif filter_type == 'ok':
            drugs = [d for d in drugs if (d.Mojodi or 0) >= 10]

        return jsonify({
            'success': True,
            'data': [d.to_dict() for d in drugs]
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500
    finally:
        session.close()


# دریافت اطلاعات یک دارو
@drugs_bp.route('/<code>', methods=['GET'])
def get_drug(code):
    session = SessionLocal()
    try:
        drug = session.query(Kala).filter(Kala.Code == code).first()

        if not drug:
            return jsonify({
                'success': False,
                'message': 'دارو یافت نشد'
            }), 404

        return jsonify({
            'success': True,
            'data': drug.to_dict()
        })
    finally:
        session.close()