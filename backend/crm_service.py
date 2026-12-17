# backend/crm_service.py

from datetime import datetime, timedelta
from database import get_crm_connection
import logging

logger = logging.getLogger(__name__)

class CRMService:

    @staticmethod
    def get_upcoming_reorders(days_ahead: int = 7):
        """لیست بیمارانی که طی X روز آینده داروی آن‌ها تمام می‌شود"""
        conn = get_crm_connection()
        cursor = conn.cursor()

        today = datetime.now().date()
        target_date = today + timedelta(days=days_ahead)

        query = '''
            SELECT 
                p.FullName AS PatientName,
                p.Mobile,
                p.NationalCode,
                d.DrugName,
                d.Ted,
                d.PurchaseDate,
                d.NextVisitDate,
                v.DoctorName
            FROM PatientDrug d
            JOIN PatientProfile p ON d.PatientId = p.PatientId
            JOIN PatientVisit v ON d.VisitId = v.VisitId
            WHERE d.NextVisitDate BETWEEN ? AND ?
            ORDER BY d.NextVisitDate ASC
        '''

        try:
            cursor.execute(query, (str(today), str(target_date)))
            columns = [column[0] for column in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            return results
        except Exception as e:
            logger.error(f"خطا در دریافت سررسید خریدها: {e}")
            return []
        finally:
            conn.close()

    @staticmethod
    def get_top_referring_doctors():
        """رتبه‌بندی پزشکان بر اساس تعداد بیمار اختصاصی"""
        conn = get_crm_connection()
        cursor = conn.cursor()

        query = '''
            SELECT 
                DoctorName,
                COUNT(DISTINCT PatientId) AS UniquePatientsCount,
                COUNT(VisitId) AS TotalPrescriptions
            FROM PatientVisit
            WHERE DoctorName IS NOT NULL AND DoctorName != ''
            GROUP BY DoctorName
            ORDER BY UniquePatientsCount DESC
        '''

        try:
            cursor.execute(query)
            columns = [column[0] for column in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            return results
        except Exception as e:
            logger.error(f"خطا در دریافت آمار پزشکان: {e}")
            return []
        finally:
            conn.close()

    @staticmethod
    def get_patients_by_doctor_name(doctor_name: str):
        """لیست بیمارانی که توسط یک پزشک خاص ارجاع داده شده‌اند"""
        conn = get_crm_connection()
        cursor = conn.cursor()

        query = '''
            SELECT DISTINCT
                p.FullName AS PatientName,
                p.Mobile,
                p.NationalCode,
                MAX(v.VisitDate) AS LastVisitDate
            FROM PatientVisit v
            JOIN PatientProfile p ON v.PatientId = p.PatientId
            WHERE v.DoctorName LIKE ?
            GROUP BY p.PatientId, p.FullName, p.Mobile, p.NationalCode
            ORDER BY LastVisitDate DESC
        '''

        try:
            cursor.execute(query, (f"%{doctor_name}%",))
            columns = [column[0] for column in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            return results
        except Exception as e:
            logger.error(f"خطا در دریافت بیماران پزشک: {e}")
            return []
        finally:
            conn.close()