from flask import Blueprint, jsonify

users_bp = Blueprint('users', __name__, url_prefix='/api/users')

@users_bp.route('/', methods=['GET'])
def get_users():
    """دریافت لیست کاربران"""
    return jsonify({
        'success': True,
        'data': []
    })

@users_bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    """دریافت اطلاعات یک کاربر"""
    return jsonify({
        'success': True,
        'data': {}
    })