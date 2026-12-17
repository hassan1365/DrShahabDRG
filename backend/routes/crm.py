# backend/routes/crm.py

from fastapi import APIRouter, Query
from crm_service import CRMService

router = APIRouter(prefix="/api/crm", tags=["CRM"])

@router.get("/reminders")
def get_reminders(days: int = Query(default=7, description="بازه زمانی روزهای آینده")):
    """دریافت لیست تماس بیمارانی که موعد شارژ داروی آن‌ها نزدیک است"""
    data = CRMService.get_upcoming_reorders(days_ahead=days)
    return {"status": "success", "count": len(data), "data": data}

@router.get("/doctors/top")
def get_top_doctors():
    """رتبه‌بندی پزشکان بر اساس بیشترین بیمار ارجاعی"""
    data = CRMService.get_top_referring_doctors()
    return {"status": "success", "data": data}

@router.get("/doctors/patients")
def get_doctor_patients(doctor_name: str = Query(..., description="نام پزشک")):
    """لیست بیماران مربوط به یک پزشک مشخص"""
    data = CRMService.get_patients_by_doctor_name(doctor_name)
    return {"status": "success", "doctor": doctor_name, "data": data}