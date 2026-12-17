from flask import Blueprint, request, jsonify
from database import SessionLocal
from models.sazeman import Sazeman
from models.kheyrie import Kheyrie
from models.bimar import Bimar

insurance_bp = Blueprint('insurance', __name__, url_prefix='/api/insurance')


@insurance_bp.route('/companies', methods=['GET'])
def get_insurance_companies():
    session = SessionLocal()
    try:
        companies = session.query(Sazeman).all()
        return jsonify({
            'success': True,
            'data': [s.to_dict() for s in companies]
        })
    finally:
        session.close()


@insurance_bp.route('/kheyrie', methods=['GET'])
def get_kheyrie():
    session = SessionLocal()
    try:
        items = session.query(Kheyrie).all()
        return jsonify({
            'success': True,
            'data': [k.to_dict() for k in items]
        })
    finally:
        session.close()


@insurance_bp.route('/patients', methods=['GET'])
def get_patients():
    search = request.args.get('q', '')
    limit = request.args.get('limit', 50, type=int)

    session = SessionLocal()
    try:
        query = session.query(Bimar)
        if search:
            query = query.filter(
                (Bimar.BimarName.like(f'%{search}%')) |
                (Bimar.CodeMeli.like(f'%{search}%'))
            )

        results = query.limit(limit).all()
        return jsonify({
            'success': True,
            'data': [b.to_dict() for b in results]
        })
    finally:
        session.close()