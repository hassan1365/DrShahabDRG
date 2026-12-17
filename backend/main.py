# backend/main.py

from fastapi import FastAPI
from database import init_crm_tables
from routes.crm import router as crm_router

app = FastAPI(title="ShahabDRG API")

# ثبت روترهای CRM
app.include_router(crm_router)

@app.on_event("startup")
def startup_db_client():
    # ساخت و بررسی جداول CRM در دیتابیس ShahabDRG هنگام اجرای برنامه
    init_crm_tables()

# کدهای قبلی main.py شما در اینجا قرار می‌گیرند...