# 🚀 سیستم آپدیت خودکار - خلاصه سریع

## ✅ نصب شده

| فایل | مقصد | توضیح |
|------|------|-------|
| `backend/update_manager.py` | منطق آپدیت | مدیریت دانلود، نصب، بازگشت |
| `backend/routes/updates.py` | API endpoints | 6 اندپوینت REST |
| `backend/app.py` | ادغام | UpdateManager اضافه شده |
| `templates/update_panel.html` | رابط کاربری | پنل آپدیت در قالب Jinja2 |
| `update_panel.html` | رابط کاربری (مستقل) | نسخه کامل HTML |
| `UPDATE_SETUP_GUIDE.md` | راهنما | دستورالعمل کامل |

---

## 🔧 نصب سریع (۳ گام)

### 1️⃣ درج پنل در صفحه اصلی
```html
<!-- templates/base.html یا صفحه اصلی -->
{% include 'update_panel.html' %}
```

### 2️⃣ تنظیم URL آپدیت
ویرایش `backend/routes/updates.py` خط ۲۵:
```python
VERSION_CHECK_URL = "https://your-update-server.com/versions.json"
```

### 3️⃣ شروع برنامه
```bash
python run.py
```
بعد از باز شدن، دکمه "📦 آپدیت" را ببینید.

---

## 📡 تنظیم سرور آپدیت

### گزینه 1: GitHub (رایگان)
```
https://github.com/YOUR_USERNAME/ShahabDRG-Updates/releases/latest
```

### گزینه 2: سرور شخصی
```json
{
  "latest_version": "1.0.51",
  "versions": {
    "1.0.51": {
      "download_url": "https://your-server.com/updates/v1.0.51/update.zip",
      "changelog": "رفع باگ‌ها",
      "size_mb": 25.5
    }
  }
}
```

---

## 🔌 API Endpoints

```
GET  /api/updates/check         → چک نسخه جدید
GET  /api/updates/version       → دریافت نسخه فعلی
POST /api/updates/download      → دانلود آپدیت
POST /api/updates/apply         → نصب آپدیت
POST /api/updates/rollback      → برگشت
GET  /api/updates/history       → سابقه
```

---

## 📦 ساختار فایل آپدیت

```
update.zip
├── backend/
│   ├── app.py
│   ├── routes/
│   └── ...
├── templates/
└── static/
```

---

## 🛡️ ویژگی‌ها

✅ پشتیبان‌گیری خودکار  
✅ بازگشت خودکار در صورت خطا  
✅ تاریخ کامل آپدیت‌ها  
✅ بدون نیاز به دست‌مایه‌کاری دستی  

---

## 🎯 روند کار

```
کاربر: "چک کردن"
         ↓
سیستم: بررسی نسخه جدید
         ↓
اگر موجود:
  کاربر: "دانلود و نصب"
         ↓
  سیستم: پشتیبان‌گیری → دانلود → نصب
         ↓
  کاربر: "شروع دوباره"
```

---

## ❌ عیب‌یابی

| مشکل | علت | حل |
|------|-----|-----|
| "خطا در چک" | URL غلط | URL را در `updates.py` بررسی کنید |
| "دانلود ناموفق" | سرور بازنمی‌دهد | URL را در مرورگر تست کنید |
| "نسخه نامشخص" | `db_config.json` فقدان | نسخه اولیه را اضافه کنید |

---

**توجه:** آپدیت‌ها تنها فایل‌های برنامه را بروزرسانی می‌کنند. اطلاعات محفوظ می‌ماند.

---

📅 **تاریخ:** 2026-12-17  
📌 **نسخه:** 1.0.50
