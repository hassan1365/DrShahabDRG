# backend/test_app.py

from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route('/api/reports/advanced')
def test_report():
    return jsonify({
        'success': True,
        'data': [
            {
                'sh_noskhe': 60430,
                'patient_name': 'پاك سرشت مهرنوش',
                'date_fac': '1405/03/01',
                'total_amount': 2187000,
                'paid_amount': 2187000,
                'remain_amount': 0,
                'cash_payment': 801660,
                'card_payment': 727000,
                'insurance_share': 658340,
                'discount': 0,
                'insurance_name': 'تامين اجتماعي الکترونيک',
                'seller_name': 'خالق رسولي',
                'cashier_name': 'خ رحيم نيا',
                'card_mask': None,
                'mobile': '09126707468',
                'payment_status': 'paid'
            }
        ],
        'count': 1,
        'stats': {
            'total': 1,
            'total_amount': 2187000,
            'total_paid': 2187000
        }
    })

@app.route('/api/test')
def test_api():
    return jsonify({'success': True, 'message': '✅ API کار می‌کند!'})

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 Test Server on port 5003")
    print("📍 http://localhost:5003/api/test")
    print("📍 http://localhost:5003/api/reports/advanced")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5003, debug=True, use_reloader=False)