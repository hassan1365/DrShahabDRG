from database import SessionLocal, get_db_connection
from models.fac_heder import FacHeder
from models.fac_radif import FacRadif
from models.kala import Kala
from models.users import Users
from datetime import datetime
import json


class InvoiceService:

    @staticmethod
    def get_invoice(sh_noskhe):
        """دریافت فاکتور با شماره نسخه"""
        session = SessionLocal()
        try:
            # دریافت سربرگ
            header = session.query(FacHeder).filter(
                FacHeder.Sh_Noskhe == sh_noskhe
            ).first()

            if not header:
                return None

            # دریافت ردیف‌ها
            items = session.query(FacRadif).filter(
                FacRadif.CodeFacHeder == header.CodeFacHeder
            ).all()

            # دریافت اطلاعات داروها
            drug_codes = [item.Code for item in items if item.Code]
            drugs = {}
            if drug_codes:
                drug_list = session.query(Kala).filter(
                    Kala.Code.in_(drug_codes)
                ).all()
                drugs = {d.Code: d.to_dict() for d in drug_list}

            result = {
                'header': header.to_dict(),
                'items': [],
                'drugs': drugs,
                'total': float(header.JamKolPardakht) if header.JamKolPardakht else 0
            }

            for item in items:
                item_dict = item.to_dict()
                item_dict['drug_info'] = drugs.get(item.Code, {})
                result['items'].append(item_dict)

            return result

        except Exception as e:
            print(f"Error getting invoice: {e}")
            return None
        finally:
            session.close()

    @staticmethod
    def search_invoices(search_term, limit=50):
        """جستجوی فاکتورها"""
        session = SessionLocal()
        try:
            query = session.query(FacHeder)

            if search_term:
                query = query.filter(
                    (FacHeder.Sh_Noskhe.like(f'%{search_term}%')) |
                    (FacHeder.BimarName.like(f'%{search_term}%'))
                )

            results = query.order_by(
                FacHeder.CodeFacHeder.desc()
            ).limit(limit).all()

            return [h.to_dict() for h in results]

        finally:
            session.close()

    @staticmethod
    def create_invoice(data):
        """ثبت فاکتور جدید"""
        session = SessionLocal()
        try:
            # ایجاد سربرگ
            header = FacHeder()
            header.Sh_Noskhe = data.get('Sh_Noskhe')
            header.BimarName = data.get('BimarName')
            header.DateFac = datetime.now()
            header.Date_Sabt = datetime.now()
            header.CodeUser = data.get('CodeUser')
            header.SahmBimar = data.get('SahmBimar', 0)
            header.SahmSazeman = data.get('SahmSazeman', 0)
            header.JamKolPardakht = data.get('JamKolPardakht', 0)
            header.State = 1  # ثبت شده
            header.SabtShod = True

            session.add(header)
            session.flush()  # برای گرفتن CodeFacHeder

            # ایجاد ردیف‌ها
            for item_data in data.get('items', []):
                item = FacRadif()
                item.CodeFacHeder = header.CodeFacHeder
                item.Code = item_data.get('Code')
                item.Ted = item_data.get('Ted', 1)
                item.Gh = item_data.get('Gh', 0)
                item.Per = item_data.get('Per', 0)
                item.Sharh = item_data.get('Sharh', '')
                item.State = 1
                item.SahmBimar = item_data.get('SahmBimar', 0)
                item.SahmSazeman = item_data.get('SahmSazeman', 0)
                item.JamRadif = item_data.get('Gh', 0) * item_data.get('Ted', 1)
                item.insert_date = datetime.now()

                session.add(item)

            session.commit()
            return header.to_dict()

        except Exception as e:
            session.rollback()
            print(f"Error creating invoice: {e}")
            return None
        finally:
            session.close()

    @staticmethod
    def update_invoice_status(sh_noskhe, status):
        """بروزرسانی وضعیت فاکتور"""
        session = SessionLocal()
        try:
            header = session.query(FacHeder).filter(
                FacHeder.Sh_Noskhe == sh_noskhe
            ).first()

            if not header:
                return False

            header.State = status
            if status == 2:  # تایید نهایی
                header.Taeed = True
                header.SabtShod = True

            session.commit()
            return True

        except Exception as e:
            session.rollback()
            print(f"Error updating invoice: {e}")
            return False
        finally:
            session.close()