# backend/debug_app.py

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import sys
import logging
import traceback

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})


# ─── تست ۱: روت ساده ───
@app.route('/api/test-debug')
def test_debug():
    return jsonify({'success': True, 'message': '✅ دیباگ کار می‌کند!'})


# ─── تست ۲: تست دیتابیس ───
@app.route('/api/test-db-simple')
def test_db_simple():
    try:
        from database import get_connection
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM [Drug].[dbo].[FacHeder]")
        count = cursor.fetchone()[0]
        conn.close()
        return jsonify({
            'success': True,
            'message': f'✅ اتصال دیتابیس برقرار است! تعداد فاکتورها: {count}'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


# ─── تست ۳: تست مدل FacHeder ───
@app.route('/api/test-model')
def test_model():
    try:
        from database import SessionLocal
        from models.fac_heder import FacHeder

        session = SessionLocal()
        result = session.query(FacHeder).filter(FacHeder.Sh_Noskhe > 0).limit(1).first()
        session.close()

        if result:
            return jsonify({
                'success': True,
                'message': '✅ مدل FacHeder کار می‌کند!',
                'sample': {
                    'Sh_Noskhe': result.Sh_Noskhe,
                    'BimarName': result.BimarName,
                    'JamKolNoskhe': result.JamKolNoskhe
                }
            })
        else:
            return jsonify({
                'success': False,
                'message': '⚠️ هیچ داده‌ای پیدا نشد'
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


# ─── تست ۴: تست گزارش ───
@app.route('/api/test-report-debug')
def test_report_debug():
    try:
        from database import SessionLocal
        from models.fac_heder import FacHeder
        from models.sazeman import Sazeman
        from models.users import Users
        from models.sandogh import Sandogh

        session = SessionLocal()

        # گرفتن ۵ فاکتور آخر
        results = session.query(FacHeder).filter(
            FacHeder.Sh_Noskhe > 0,
            FacHeder.CodeSazeMan != 2000
        ).limit(5).all()

        data = []
        for h in results:
            # اطلاعات بیمه
            insurance_obj = session.query(Sazeman).filter(
                Sazeman.CodeSazeMan == h.CodeSazeMan
            ).first()

            # فروشنده
            seller = session.query(Users).filter(
                Users.Id == h.CodeUser
            ).first()

            data.append({
                'sh_noskhe': h.Sh_Noskhe,
                'patient_name': h.BimarName,
                'date_fac': h.DateFac,
                'jam_kol_noskhe': float(h.JamKolNoskhe) if h.JamKolNoskhe else 0,
                'ezafe_daryafty': float(h.EzafeDaryafty) if h.EzafeDaryafty else 0,
                'hagh_fani': float(h.HaghFani) if h.HaghFani else 0,
                'sahm_sazeman': float(h.SahmSazeman) if h.SahmSazeman else 0,
                'insurance_name': insurance_obj.Sazeman if insurance_obj else 'آزاد',
                'seller_name': f"{seller.fname} {seller.Lname}" if seller else 'نامشخص'
            })

        session.close()

        return jsonify({
            'success': True,
            'count': len(data),
            'data': data
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


# ─── صفحه اصلی ───
@app.route('/')
def home():
    return jsonify({
        'status': '✅ سرور دیباگ روشن است!',
        'endpoints': {
            'test_debug': '/api/test-debug',
            'test_db_simple': '/api/test-db-simple',
            'test_model': '/api/test-model',
            'test_report_debug': '/api/test-report-debug'
        }
    })


if __name__ == '__main__':
    print("=" * 50)
    print("🐛 Debug Server")
    print("📍 http://localhost:5000")
    print("📍 http://localhost:5000/api/test-debug")
    print("📍 http://localhost:5000/api/test-db-simple")
    print("📍 http://localhost:5000/api/test-model")
    print("📍 http://localhost:5000/api/test-report-debug")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=True)