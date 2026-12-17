from flask import Blueprint, request, jsonify
from database import SessionLocal
from models.fac_heder_buy import FacHederBuy
from models.fac_radif_buy import FacRadifBuy
from models.fard import Fard

buy_bp = Blueprint('buy', __name__, url_prefix='/api/buy')


@buy_bp.route('/invoices', methods=['GET'])
def get_buy_invoices():
    limit = request.args.get('limit', 50, type=int)

    session = SessionLocal()
    try:
        query = session.query(FacHederBuy).order_by(
            FacHederBuy.idf.desc()
        ).limit(limit)

        results = query.all()
        return jsonify({
            'success': True,
            'data': [h.to_dict() for h in results],
            'count': len(results)
        })
    finally:
        session.close()


@buy_bp.route('/invoice/<int:idf>', methods=['GET'])
def get_buy_invoice(idf):
    session = SessionLocal()
    try:
        header = session.query(FacHederBuy).filter(
            FacHederBuy.idf == idf
        ).first()

        if not header:
            return jsonify({
                'success': False,
                'message': 'فاکتور خرید یافت نشد'
            }), 404

        items = session.query(FacRadifBuy).filter(
            FacRadifBuy.Filter == idf
        ).all()

        return jsonify({
            'success': True,
            'data': {
                'header': header.to_dict(),
                'items': [item.to_dict() for item in items]
            }
        })
    finally:
        session.close()


@buy_bp.route('/suppliers', methods=['GET'])
def get_suppliers():
    session = SessionLocal()
    try:
        suppliers = session.query(Fard).all()
        return jsonify({
            'success': True,
            'data': [s.to_dict() for s in suppliers]
        })
    finally:
        session.close()