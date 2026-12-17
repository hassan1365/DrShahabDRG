from flask import Blueprint, request, jsonify
from database import SessionLocal

returns_bp = Blueprint('returns', __name__, url_prefix='/api/returns')


@returns_bp.route('/', methods=['POST'])
def create_return():
    data = request.json

    # اینجا می‌تونید مرجوعی رو در دیتابیس ثبت کنید
    # فعلاً فقط لاگ می‌کنیم

    return jsonify({
        'success': True,
        'message': 'مرجوعی ثبت شد',
        'data': data
    })