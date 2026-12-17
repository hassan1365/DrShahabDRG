# 🏥 ShahabDRG v1.0.50 - Complete Package

**سیستم مدیریت داروخانه شهاب** | Pharmacy Management System with Auto-Update

---

## 📦 محتویات (Contents)

```
ShahabDRG-Complete/
│
├── 📂 backend/                    ← Flask Backend
│   ├── app.py                     (Main application + UpdateManager)
│   ├── update_manager.py          (Auto-update logic) ⭐ NEW
│   ├── routes/
│   │   ├── updates.py             (API endpoints for updates) ⭐ NEW
│   │   ├── reports.py
│   │   └── ...
│   ├── database.py
│   ├── config.py
│   └── ...
│
├── 📂 templates/                  ← HTML Templates
│   ├── update_panel.html          (Jinja2 update UI) ⭐ NEW
│   ├── base.html
│   ├── index.html
│   └── ...
│
├── 📂 static/                     ← CSS, JS, Images
│   ├── css/
│   ├── js/
│   └── images/
│
├── 📂 frontend/                   ← Standalone HTML (optional)
│   └── index.html
│
├── 🐍 run.py                      (Entry point - python run.py)
├── 📄 VERSION.txt                 (Current version)
├── 📄 db_config.json              (Database config)
│
├── 📚 DOCUMENTATION/
│   ├── README.md                  (This file)
│   ├── UPDATE_SETUP_GUIDE.md      (Complete setup guide - فارسی)
│   ├── UPDATE_QUICK_REFERENCE.md  (Quick start - فارسی)
│   ├── COMPLETION_CHECKLIST.md    (Feature checklist - فارسی)
│   ├── INSTALL_INSTRUCTIONS.txt   (Step-by-step guide)
│   └── CHANGES.md                 (Change log)
│
├── 📄 update_panel.html           (Standalone update UI)
└── 🗂️ backups/                    (Auto-created for updates)
```

---

## 🚀 Quick Start

### 1️⃣ Install & Run
```bash
cd ShahabDRG-Complete
python run.py
```

Open: http://localhost:5000

### 2️⃣ Enable Auto-Update System
Add to your template (base.html or index.html):
```html
{% include 'update_panel.html' %}
```

### 3️⃣ Configure Update Server
Edit: `backend/routes/updates.py` (Line 25)
```python
VERSION_CHECK_URL = "YOUR_SERVER_URL"
```

**Choose one:**
- **GitHub**: `https://api.github.com/repos/USERNAME/ShahabDRG-Updates/releases/latest`
- **Self-hosted**: `https://your-server.com/updates/versions.json`

### 4️⃣ Test
- Click "📦 آپدیت" button in app
- Click "🔍 چک کردن آپدیت‌های جدید"
- System will check for new versions

---

## ✨ What's New in This Version

### Auto-Update System ⭐
- ✅ Automatic version checking
- ✅ Safe download & extraction
- ✅ Automatic backup before update
- ✅ Automatic rollback on failure
- ✅ Full update history
- ✅ No data loss (database preserved)
- ✅ User-friendly UI panel (Persian + English)
- ✅ RTL support (فارسی)

### Backend Components
- `backend/update_manager.py` (230 lines)
  - UpdateManager class
  - Version management
  - Download & install handling
  - Backup & rollback logic
  - History tracking

- `backend/routes/updates.py` (220 lines)
  - 6 REST API endpoints
  - Full error handling
  - Logging & audit trail

### Frontend Components
- `templates/update_panel.html` (Jinja2 template)
- `update_panel.html` (Standalone HTML)
- Responsive design
- Persian & English support
- Real-time progress indication

---

## 📡 Architecture

```
User Interface (Browser)
        ↓ (Fetch API calls)
Flask Routes (/api/updates/*)
        ↓
UpdateManager (Core Logic)
    ├─ Version Checking
    ├─ Backup Management
    ├─ Download Handler
    ├─ Installation Logic
    ├─ Rollback Handler
    └─ History Tracking
        ↓
File System & Database
```

---

## 🔄 Update Workflow

| User Action | System Action |
|---|---|
| Click "Check Updates" | Compare versions with server, display new version info |
| Click "Download & Install" | Create backup → Download → Extract → Update version |
| Error occurs | Auto-rollback to previous version |
| Restart app | New version loads, data preserved |

---

## 🛡️ Safety Features

✅ **Automatic Backup**
- Full backup before each update
- Stored in `backups/` directory
- Easy manual rollback

✅ **Error Handling**
- Try-catch on all operations
- Automatic rollback on failure
- User-friendly error messages

✅ **Data Integrity**
- Database preserved
- User data untouched
- Only application files updated

✅ **Verification**
- File validation after download
- Version tracking
- Complete audit log

---

## 📚 Documentation Guide

| Document | For | Language |
|---|---|---|
| **UPDATE_SETUP_GUIDE.md** | Complete setup (most detailed) | فارسی |
| **UPDATE_QUICK_REFERENCE.md** | Quick reference | فارسی |
| **COMPLETION_CHECKLIST.md** | Feature list & verification | فارسی |
| **INSTALL_INSTRUCTIONS.txt** | Step-by-step setup | English + فارسی |
| **CHANGES.md** | Version history | English |

---

## 🔧 Configuration

### Version File: `VERSION.txt`
```
1.0.50
```

### Database Config: `db_config.json`
Must include:
```json
{
  "app": {
    "version": "1.0.50"
  },
  ...
}
```

### Update Server Config: `backend/routes/updates.py`
Line 25:
```python
VERSION_CHECK_URL = "https://your-server/updates/check"
```

---

## 📊 API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/updates/check` | Check for new versions |
| GET | `/api/updates/version` | Get current version |
| POST | `/api/updates/download` | Download update |
| POST | `/api/updates/apply` | Apply update |
| POST | `/api/updates/rollback` | Rollback to previous version |
| GET | `/api/updates/history` | Get update history |

---

## 🐛 Troubleshooting

### "خطا در چک کردن آپدیت" (Check updates error)
→ Verify `VERSION_CHECK_URL` in `backend/routes/updates.py`

### "دانلود ناموفق" (Download failed)
→ Check server URL and internet connection

### "نسخه نامشخص" (Unknown version)
→ Add "version" field to `db_config.json`

### "بازگشت ناموفق" (Rollback failed)
→ Check `backups/` folder and backup files

**For more help:** See `UPDATE_SETUP_GUIDE.md` (عیب‌یابی section)

---

## 📋 Before Deployment

- [ ] Add `{% include 'update_panel.html' %}` to your template
- [ ] Configure `VERSION_CHECK_URL` in `backend/routes/updates.py`
- [ ] Test update checking in app
- [ ] Create first update package (ZIP file)
- [ ] Upload to your server
- [ ] Test download & install process
- [ ] Verify rollback works
- [ ] Check database is preserved

**See:** `COMPLETION_CHECKLIST.md` for full verification list

---

## 📦 Update Package Format

Create update packages as ZIP files:
```
update-1.0.51.zip
├── backend/
│   ├── app.py
│   ├── routes/
│   │   └── reports.py
│   └── ...
├── templates/
│   ├── index.html
│   └── ...
└── static/
    ├── css/
    └── js/
```

---

## 🌐 Server Setup Options

### Option 1: GitHub Releases (Free)
1. Create GitHub repo: `ShahabDRG-Updates`
2. Create releases with version tags
3. Attach `.zip` files
4. Use GitHub API URL in config

### Option 2: Self-Hosted Server
1. Create `/updates/` directory on server
2. Upload version.json:
```json
{
  "latest_version": "1.0.51",
  "download_url": "https://your-server/updates/update-1.0.51.zip",
  "release_notes": "..."
}
```
3. Use server URL in config

---

## 📞 Support

- **Setup Issues?** → `UPDATE_SETUP_GUIDE.md`
- **Quick Reference?** → `UPDATE_QUICK_REFERENCE.md`
- **Verification?** → `COMPLETION_CHECKLIST.md`
- **Step-by-Step?** → `INSTALL_INSTRUCTIONS.txt`

---

## 📝 System Info

| Property | Value |
|---|---|
| **Version** | 1.0.50 |
| **Backend** | Flask + Python |
| **Frontend** | HTML + JavaScript |
| **Database** | SQLite |
| **Language** | فارسی (Persian) + English |
| **Auto-Update** | ✅ Included |
| **Data Backup** | ✅ Automatic |
| **Rollback** | ✅ Automatic |

---

## ✅ Ready to Deploy!

Your ShahabDRG pharmacy management system now has a complete, production-ready auto-update system.

Users can keep their app up-to-date without manual intervention.
Data is preserved. Errors are handled. Everything is backed up.

🚀 **You're ready to go!**

---

**Last Updated:** 2026-12-17  
**Prepared by:** Kiro (AI Development Environment)  
**Package Version:** Complete v1.0.50
