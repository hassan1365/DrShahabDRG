# hello.py

from flask import Flask
app = Flask(__name__)

@app.route('/')
def hello():
    return 'Hello World!'

if __name__ == '__main__':
    print("🚀 سرور در حال اجراست: http://localhost:5000")
    app.run(host='0.0.0.0', port=5003, debug=True)