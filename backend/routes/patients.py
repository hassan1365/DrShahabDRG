# -*- coding: utf-8 -*-
"""Patient CRM / پرونده بیماران.

این ماژول روی جداول قدیمی داروخانه به صورت read-only کار می‌کند و فقط
جداول CRM جدید خودش را ایجاد/استفاده می‌کند.
"""
from flask import Blueprint, request, jsonify, send_file
from sqlalchemy import text, bindparam
from database import engine, crm_engine, CRM_DB_NAME, CONFIG_FILE
from datetime import datetime, timedelta
from io import BytesIO
import os, json

# ─── وابستگی‌های اختیاری ───
# اگر این پکیج‌ها روی محیط اجرا (مخصوصاً نسخه‌ی exe) نصب/باندل نشده باشند،
# نباید کل بخش «پرونده بیماران» از کار بیفتد. فقط همان یک قابلیتی که به
# آن‌ها نیاز دارد غیرفعال می‌شود و بقیه‌ی route ها عادی کار می‌کنند.
try:
    import jdatetime
except ImportError:
    jdatetime = None

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
except ImportError:
    openpyxl = None
    get_column_letter = None

patients_bp = Blueprint('patients', __name__, url_prefix='/api/patients')

DDL = r'''
IF OBJECT_ID(N'dbo.PatientProfile', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PatientProfile (
        PatientId INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        NationalCode VARCHAR(20) NULL,
        Mobile VARCHAR(20) NULL,
        FirstName NVARCHAR(100) NULL,
        LastName NVARCHAR(150) NULL,
        FatherName NVARCHAR(100) NULL,
        Gender NVARCHAR(30) NULL,
        BirthDate VARCHAR(50) NULL,
        PrimaryInsuranceCode INT NULL,
        PrimaryInsuranceName NVARCHAR(100) NULL,
        SupplementaryInsuranceName NVARCHAR(100) NULL,
        IsLoyal BIT NOT NULL CONSTRAINT DF_PatientProfile_IsLoyal DEFAULT(0),
        LoyaltyScore DECIMAL(18,2) NOT NULL CONSTRAINT DF_PatientProfile_LoyaltyScore DEFAULT(0),
        Notes NVARCHAR(1000) NULL,
        CreatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientProfile_CreatedAt DEFAULT(SYSDATETIME()),
        UpdatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientProfile_UpdatedAt DEFAULT(SYSDATETIME())
    );
    CREATE INDEX IX_PatientProfile_NationalCode ON dbo.PatientProfile(NationalCode);
    CREATE INDEX IX_PatientProfile_Mobile ON dbo.PatientProfile(Mobile);
END;

IF OBJECT_ID(N'dbo.PatientLegacy', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PatientLegacy (
        PatientId INT NOT NULL,
        IdBimar INT NOT NULL,
        NationalCode VARCHAR(20) NULL,
        Mobile VARCHAR(20) NULL,
        CreatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientLegacy_CreatedAt DEFAULT(SYSDATETIME()),
        CONSTRAINT PK_PatientLegacy PRIMARY KEY(PatientId, IdBimar),
        CONSTRAINT FK_PatientLegacy_Profile FOREIGN KEY(PatientId) REFERENCES dbo.PatientProfile(PatientId)
    );
    CREATE INDEX IX_PatientLegacy_IdBimar ON dbo.PatientLegacy(IdBimar);
END;

IF OBJECT_ID(N'dbo.PatientVisit', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PatientVisit (
        PatientVisitId BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        PatientId INT NOT NULL,
        CodeFacHeder INT NOT NULL,
        ShNoskhe INT NULL,
        VisitDate INT NULL,
        CreateDate DATETIME NULL,
        CodeDr INT NULL,
        DoctorMama INT NULL,
        CodeSazeMan INT NULL,
        InsuranceName NVARCHAR(100) NULL,
        TotalAmount DECIMAL(18,2) NULL,
        PaidAmount DECIMAL(18,2) NULL,
        RemainAmount AS (ISNULL(TotalAmount,0)-ISNULL(PaidAmount,0)) PERSISTED,
        IsInPerson BIT NULL,
        CreatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientVisit_CreatedAt DEFAULT(SYSDATETIME()),
        CONSTRAINT UQ_PatientVisit UNIQUE(PatientId, CodeFacHeder),
        CONSTRAINT FK_PatientVisit_Profile FOREIGN KEY(PatientId) REFERENCES dbo.PatientProfile(PatientId)
    );
    CREATE INDEX IX_PatientVisit_PatientDate ON dbo.PatientVisit(PatientId, VisitDate DESC);
END;

IF OBJECT_ID(N'dbo.PatientFollowUp', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PatientFollowUp (
        FollowUpId BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        PatientId INT NOT NULL,
        CodeFacHeder INT NULL,
        FollowUpType VARCHAR(40) NOT NULL,
        Priority VARCHAR(20) NOT NULL CONSTRAINT DF_PatientFollowUp_Priority DEFAULT('normal'),
        DueDate INT NULL,
        DueTime VARCHAR(10) NULL,
        AssignedUserId INT NULL,
        Status VARCHAR(20) NOT NULL CONSTRAINT DF_PatientFollowUp_Status DEFAULT('open'),
        Phone VARCHAR(20) NULL,
        Result NVARCHAR(1000) NULL,
        Description NVARCHAR(2000) NULL,
        CreatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientFollowUp_CreatedAt DEFAULT(SYSDATETIME()),
        CompletedAt DATETIME2 NULL,
        CONSTRAINT FK_PatientFollowUp_Profile FOREIGN KEY(PatientId) REFERENCES dbo.PatientProfile(PatientId)
    );
    CREATE INDEX IX_PatientFollowUp_Due ON dbo.PatientFollowUp(DueDate, Status);
END;
'''


def _clean(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in ('null', 'none'):
        return None
    return s


def _valid_national(v):
    s = _clean(v)
    if not s or not s.isdigit() or len(s) != 10:
        return False
    if len(set(s)) == 1:
        return False
    return True


def _valid_mobile(v):
    s = _clean(v)
    if not s or not s.isdigit():
        return False
    if s in ('0', '1') or len(s) < 10 or len(set(s)) == 1:
        return False
    # مقادیر تستی/placeholder پرتکرار در داده قدیمی
    if s.startswith('090000') or s.startswith('091000') or s.startswith('000') or s.startswith('111') or s.startswith('777'):
        return False
    return True


def _rows(result):
    return [dict(r._mapping) for r in result]



EXTRA_DDL = r'''
IF OBJECT_ID(N'dbo.PatientDrugSchedule', N'U') IS NULL
BEGIN
 CREATE TABLE dbo.PatientDrugSchedule(
   Id INT IDENTITY(1,1) PRIMARY KEY,
   CodeFacHeder INT NOT NULL,
   DrugCode INT NULL,
   LastBuyDate DATE NULL,
   DailyUsage FLOAT NULL,
   DaysSupply INT NULL,
   NextVisitDate DATETIME NULL,
   CreatedAt DATETIME DEFAULT(GETDATE())
 );
 CREATE INDEX IX_PatientDrugSchedule_NextVisitDate ON dbo.PatientDrugSchedule(NextVisitDate);
END
'''


EXTRA_DDL = EXTRA_DDL + r'''
IF OBJECT_ID(N'dbo.PatientDrugReorderRule', N'U') IS NULL
BEGIN
 CREATE TABLE dbo.PatientDrugReorderRule(
   DrugCode INT NOT NULL PRIMARY KEY,
   DrugName NVARCHAR(300) NULL,
   ExcludeFromReorder BIT NOT NULL CONSTRAINT DF_PatientDrugReorderRule_Exclude DEFAULT(1),
   Note NVARCHAR(1000) NULL,
   UpdatedAt DATETIME2 NOT NULL CONSTRAINT DF_PatientDrugReorderRule_Updated DEFAULT(SYSDATETIME())
 );
END;

IF OBJECT_ID(N'dbo.PatientFollowUpStatus', N'U') IS NULL
BEGIN
 CREATE TABLE dbo.PatientFollowUpStatus(
   StatusCode VARCHAR(30) NOT NULL PRIMARY KEY,
   StatusName NVARCHAR(100) NOT NULL,
   SortOrder INT NOT NULL DEFAULT(0),
   IsActive BIT NOT NULL DEFAULT(1)
 );
 IF NOT EXISTS (SELECT 1 FROM dbo.PatientFollowUpStatus WHERE StatusCode='open')
   INSERT INTO dbo.PatientFollowUpStatus(StatusCode,StatusName,SortOrder) VALUES
   ('open',N'نیاز به تماس',1),
   ('contacted',N'تماس گرفته شد',2),
   ('no_answer',N'پاسخ نداد',3),
   ('ordered',N'سفارش/خرید انجام شد',4),
   ('postponed',N'موکول شد',5),
   ('closed',N'بسته شد',6);
END;
'''

def ensure_tables():
    with crm_engine.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text(EXTRA_DDL))



@patients_bp.route('/analytics/doctors', methods=['GET'])
def doctor_analytics():
    sql=text("""SELECT TOP 100 d.CodeDr,d.NameDr,
    COUNT(DISTINCT h.CodeFacHeder) PatientCount,
    COUNT(*) PrescriptionCount,
    SUM(ISNULL(h.JamKolNoskhe,0)) TotalAmount
    FROM dbo.FacHeder h
    JOIN dbo.FacRadif r ON r.CodeFacHeder=h.CodeFacHeder
    JOIN dbo.Dr d ON d.CodeDr=r.CodeDr
    GROUP BY d.CodeDr,d.NameDr ORDER BY PatientCount DESC""")
    with engine.begin() as c:
        return jsonify(_rows(c.execute(sql)))

@patients_bp.route('/analytics/drugs', methods=['GET'])
def drug_analytics():
    sql=text("""SELECT TOP 100 k.Code,k.FaName,
    COUNT(DISTINCT r.CodeFacHeder) PatientCount,
    SUM(ISNULL(r.Ted,0)) TotalCount
    FROM dbo.FacRadif r JOIN dbo.Kala k ON k.Code=r.Code
    GROUP BY k.Code,k.FaName ORDER BY PatientCount DESC""")
    with engine.begin() as c:
        return jsonify(_rows(c.execute(sql)))

@patients_bp.route('/analytics/insurance', methods=['GET'])
def insurance_analytics():
    sql=text("""SELECT TOP 100 s.CodeSazeMan,s.Sazeman,
    COUNT(DISTINCT h.CodeFacHeder) PatientCount,
    SUM(ISNULL(h.JamKolNoskhe,0)) TotalAmount
    FROM dbo.FacHeder h JOIN dbo.SazeMan s ON s.CodeSazeMan=h.CodeSazeMan
    GROUP BY s.CodeSazeMan,s.Sazeman ORDER BY PatientCount DESC""")
    with engine.begin() as c:
        return jsonify(_rows(c.execute(sql)))

@patients_bp.route('/upcoming-drugs', methods=['GET'])
def upcoming_drugs():
    hours=request.args.get('hours',72,type=int)
    sql=text("""SELECT TOP 500 * FROM dbo.PatientDrugSchedule
    WHERE NextVisitDate BETWEEN GETDATE() AND DATEADD(hour,:hours,GETDATE())
    ORDER BY NextVisitDate""")
    with engine.begin() as c:
        return jsonify(_rows(c.execute(sql,{"hours":hours})))




def _jalali_to_gregorian(jy, jm, jd):
    jy -= 979; jm -= 1; jd -= 1
    j_day_no = 365*jy + jy//33*8 + ((jy%33)+3)//4
    for i in range(jm): j_day_no += 31 if i < 6 else 30
    j_day_no += jd
    g_day_no = j_day_no + 79
    gy = 400*(g_day_no//146097); g_day_no %= 146097
    leap = True
    if g_day_no >= 36525:
        g_day_no -= 1; gy += 100*(g_day_no//36524); g_day_no %= 36524
        if g_day_no >= 365: g_day_no += 1
    gy += 4*(g_day_no//1461); g_day_no %= 1461
    if g_day_no >= 366:
        leap = False; g_day_no -= 1; gy += g_day_no//365; g_day_no %= 365
    else: leap = True
    gd = g_day_no + 1
    mdays=[31,29 if leap else 28,31,30,31,30,31,31,30,31,30,31]
    gm=1
    while gd > mdays[gm-1]: gd -= mdays[gm-1]; gm += 1
    return datetime(gy,gm,gd)

def _load_instruction_rules():
    """قواعد استخراج‌شده از فایل دستور مصرف ارسالی کاربر."""
    path = os.path.join(os.path.dirname(CONFIG_FILE), 'data', 'instruction_rules.json')
    try:
        with open(path, 'r', encoding='utf-8-sig') as f:
            rows = json.load(f)
        return {str(x.get('instruction_code')): x for x in rows}
    except Exception:
        return {}

INSTRUCTION_RULES = _load_instruction_rules()


def _next_due(row, rule=None):
    """محاسبه سررسید بر اساس مقدار مصرف، و در صورت وجود نوع دستور، rule آن."""
    try:
        ted = float(row.get('Ted') or 0)
        if ted <= 0:
            return None

        rule = rule or INSTRUCTION_RULES.get(str(row.get('CodeDastorDarie') or ''))
        if rule:
            if int(rule.get('prn') or 0) == 1:
                return None
            if int(rule.get('review') or 0) == 1:
                return None
            daily = float(rule.get('daily_amount') or 0)
            max_days = float(rule.get('max_days') or 0)
        else:
            daily = 0
            max_days = 0

        freq = float(row.get('TimesAday') or 0)
        dose = float(row.get('Dose') or 0)
        tedroz = float(row.get('tedroz') or 0)
        repeat = float(row.get('Repeat') or 0)

        if daily <= 0:
            daily = freq * (dose if dose > 0 else 1) if freq > 0 else (tedroz if tedroz > 0 else 0)
        if daily <= 0:
            return None

        days = max(1, int(__import__('math').ceil(ted / daily)))
        if max_days > 0:
            days = min(days, int(max_days))
        if repeat > 1:
            days *= int(repeat)

        ds = str(row.get('DateNoskhe') or '').replace('/','').replace('-','')
        if len(ds) != 8 or not ds.isdigit():
            return None
        base = _jalali_to_gregorian(int(ds[:4]), int(ds[4:6]), int(ds[6:8]))
        return base + timedelta(days=days)
    except Exception:
        return None

@patients_bp.route('/analytics/patients', methods=['GET'])
def patients_analytics():
    mode=(_clean(request.args.get('mode')) or 'frequent').lower()
    limit=min(max(request.args.get('limit',500,type=int),1),5000)
    doctor=_clean(request.args.get('doctor_code')) or ''
    doctors=[x.strip() for x in doctor.split(',') if x.strip()]
    insurance=_clean(request.args.get('insurance_code')) or ''
    drug=_clean(request.args.get('drug_code')) or ''
    q=_clean(request.args.get('q')) or ''
    date_from=_clean(request.args.get('date_from')) or ''
    date_to=_clean(request.args.get('date_to')) or ''
    valid="LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10 AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) NOT LIKE '%[^0-9]%' AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) <> REPLICATE(LEFT(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))),1),10)"
    where=[valid]; params={'limit':limit}
    if doctors:
        where.append("CAST(h.CodeDr AS VARCHAR(30)) IN :doctors")
        params['doctors']=tuple(doctors)
    if insurance: where.append("CAST(h.CodeSazeMan AS VARCHAR(30))=:insurance"); params['insurance']=insurance
    if drug: where.append("EXISTS (SELECT 1 FROM dbo.FacRadif rr WHERE rr.CodeFacHeder=h.CodeFacHeder AND CAST(rr.Code AS VARCHAR(30))=:drug)"); params['drug']=drug
    if q:
        where.append("(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) LIKE :q OR LTRIM(RTRIM(ISNULL(h.mobile,''))) LIKE :q OR LTRIM(RTRIM(ISNULL(h.BimarName,''))) LIKE :q)")
        params['q']=f'%{q}%'
    if date_from: where.append("h.DateNoskhe>=:date_from"); params['date_from']=date_from
    if date_to: where.append("h.DateNoskhe<=:date_to"); params['date_to']=date_to
    if mode == 'today':
        today_j = jdatetime.datetime.now().strftime('%Y%m%d')
        where.append("h.DateNoskhe=:today_j")
        params['today_j'] = today_j
    order={'top_spenders':'SUM(ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0)) DESC','recent':'MAX(h.DateNoskhe) DESC','all':'MAX(h.DateNoskhe) DESC','inactive':'MAX(h.DateNoskhe) ASC','frequent':'COUNT(DISTINCT h.CodeFacHeder) DESC'}.get(mode,'COUNT(DISTINCT h.CodeFacHeder) DESC')
    sql=text(f"""SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) NationalCode, MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) Mobile,
        MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) PatientName, COUNT(DISTINCT h.CodeFacHeder) VisitCount,
        SUM(ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0)) TotalAmount,
        MAX(h.DateNoskhe) LastVisitDate
        FROM dbo.FacHeder h WHERE {' AND '.join(where)}
        GROUP BY LTRIM(RTRIM(h.ShomareMeli)) ORDER BY {order}""")
    try:
        with engine.connect() as c: rows=_rows(c.execute(sql,params))
        # آخرین نسخه دارویی هر بیمار برای برآورد دوره بعدی
        for x in rows:
            q=text("""SELECT TOP 1 r.Ted,r.tedroz,r.TimesAday,r.Dose,r.Repeat,r.CodeDastorDarie,h.DateNoskhe
                     FROM dbo.FacHeder h JOIN dbo.FacRadif r ON r.CodeFacHeder=h.CodeFacHeder
                     WHERE LTRIM(RTRIM(h.ShomareMeli))=:n ORDER BY h.CodeFacHeder DESC""")
            with engine.connect() as c: rr=_rows(c.execute(q,{'n':x['NationalCode']}))
            due=_next_due(rr[0]) if rr else None
            x['NextDueDate']=due.strftime('%Y-%m-%d %H:%M') if due else None
        return jsonify({'success':True,'data':rows})
    except Exception as e: return jsonify({'success':False,'message':str(e)}),500

@patients_bp.route('/analytics/drug-patients', methods=['GET'])
def drug_patients_analytics():
    code=_clean(request.args.get('drug_code')) or ''
    limit=min(max(request.args.get('limit',500,type=int),1),1000)
    if not code: return jsonify({'success':False,'message':'کد دارو الزامی است'}),400
    try:
        sql=text("""SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) NationalCode,MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) Mobile,
          MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) PatientName,MAX(k.FaName) DrugName,
          COUNT(DISTINCT h.CodeFacHeder) PrescriptionCount,SUM(ISNULL(r.Ted,0)) TotalQuantity,MAX(h.DateNoskhe) LastPrescriptionDate
          FROM dbo.FacHeder h JOIN dbo.FacRadif r ON r.CodeFacHeder=h.CodeFacHeder LEFT JOIN dbo.Kala k ON k.Code=r.Code
          WHERE CAST(r.Code AS VARCHAR(30))=:code AND LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10
          GROUP BY LTRIM(RTRIM(h.ShomareMeli)) ORDER BY MAX(h.DateNoskhe) DESC""")
        with engine.connect() as c: rows=_rows(c.execute(sql,{'code':code,'limit':limit}))
        return jsonify({'success':True,'data':rows})
    except Exception as e: return jsonify({'success':False,'message':str(e)}),500

@patients_bp.route('/analytics/due-72', methods=['GET'])
def due_72():
    ensure_tables()
    """آخرین دوره مصرف هر دارو برای هر بیمار؛ فقط موارد سررسید تا ۷۲ ساعت."""
    try:
        sql = text("""
        WITH R AS (
          SELECT
            LTRIM(RTRIM(h.ShomareMeli)) AS ShomareMeli,
            NULLIF(LTRIM(RTRIM(h.mobile)),'') AS mobile,
            NULLIF(LTRIM(RTRIM(h.BimarName)),'') AS BimarName,
            r.Code AS DrugCode,
            k.FaName AS DrugName,
            r.Ted, r.tedroz, r.TimesAday, r.Dose, r.Repeat,
            r.CodeDastorDarie,
            h.DateNoskhe,
            h.CodeFacHeder,
            ROW_NUMBER() OVER (
              PARTITION BY LTRIM(RTRIM(h.ShomareMeli)), r.Code
              ORDER BY h.DateNoskhe DESC, h.CodeFacHeder DESC, r.CodeRadifFac DESC
            ) AS rn
          FROM dbo.FacHeder h
          JOIN dbo.FacRadif r ON r.CodeFacHeder=h.CodeFacHeder
          LEFT JOIN dbo.Kala k ON k.Code=r.Code
          WHERE LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10
        )
        SELECT R.*, ISNULL(E.ExcludeFromReorder,0) AS ExcludeFromReorder,
               E.Note AS ExcludeNote
        FROM R
        LEFT JOIN ShahabDRG.dbo.PatientDrugReorderRule E ON E.DrugCode=R.DrugCode
        WHERE R.rn=1
        """)
        with engine.connect() as c:
            rows = _rows(c.execute(sql))

        out = []
        now = datetime.now()
        for r in rows:
            if int(r.get('ExcludeFromReorder') or 0) == 1:
                continue
            rule = INSTRUCTION_RULES.get(str(r.get('CodeDastorDarie') or ''))
            due = _next_due(r, rule)
            if not due:
                continue
            hrs = (due-now).total_seconds()/3600
            if 0 <= hrs <= 72:
                daily = float((rule or {}).get('daily_amount') or 0)
                if daily <= 0:
                    daily = (float(r.get('TimesAday') or 0) or 1) * (float(r.get('Dose') or 0) or 1)
                days = max(1, int(__import__('math').ceil(float(r.get('Ted') or 0)/daily))) if daily else 0
                r['InstructionText'] = (rule or {}).get('text')
                r['NextDueDate'] = due.strftime('%Y-%m-%d %H:%M')
                r['HoursRemaining'] = round(hrs,1)
                r['DaysSupply'] = days
                r['NeedsReview'] = int((rule or {}).get('review') or 0)
                out.append(r)
        out.sort(key=lambda x: x['HoursRemaining'])
        return jsonify({'success': True, 'data': out})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500



@patients_bp.route('/reorder/exceptions', methods=['GET', 'POST'])
def reorder_exceptions():
    try:
        ensure_tables()
        if request.method == 'POST':
            data=request.get_json(silent=True) or {}
            code=int(data.get('drug_code') or 0)
            if not code: return jsonify({'success':False,'message':'کد دارو الزامی است'}),400
            name=_clean(data.get('drug_name')) or ''
            note=_clean(data.get('note')) or ''
            excluded=1 if data.get('exclude', True) else 0
            with crm_engine.begin() as c:
                c.execute(text("""
                  MERGE dbo.PatientDrugReorderRule AS t
                  USING (SELECT :code AS DrugCode) AS s ON t.DrugCode=s.DrugCode
                  WHEN MATCHED THEN UPDATE SET DrugName=:name, ExcludeFromReorder=:excluded, Note=:note, UpdatedAt=SYSDATETIME()
                  WHEN NOT MATCHED THEN INSERT(DrugCode,DrugName,ExcludeFromReorder,Note) VALUES(:code,:name,:excluded,:note);
                """), {'code':code,'name':name,'excluded':excluded,'note':note})
            return jsonify({'success':True})
        q=_clean(request.args.get('q')) or ''
        with crm_engine.connect() as c:
            rows=_rows(c.execute(text("""
              SELECT DrugCode,DrugName,ExcludeFromReorder,Note,UpdatedAt
              FROM dbo.PatientDrugReorderRule
              WHERE (:q='' OR DrugName LIKE :like OR CAST(DrugCode AS VARCHAR(30)) LIKE :like)
              ORDER BY DrugName
            """), {'q':q,'like':f'%{q}%'}))
        return jsonify({'success':True,'data':rows})
    except Exception as e:
        return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/reorder/exceptions/<int:drug_code>', methods=['DELETE'])
def delete_reorder_exception(drug_code):
    try:
        with crm_engine.begin() as c:
            c.execute(text("DELETE FROM dbo.PatientDrugReorderRule WHERE DrugCode=:code"), {'code':drug_code})
        return jsonify({'success':True})
    except Exception as e:
        return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/followups/<int:followup_id>/status', methods=['POST'])
def update_followup_status(followup_id):
    try:
        data=request.get_json(silent=True) or {}
        status=_clean(data.get('status')) or 'open'
        result=_clean(data.get('result')) or None
        with crm_engine.begin() as c:
            c.execute(text("""
              UPDATE dbo.PatientFollowUp
              SET Status=:status, Result=COALESCE(:result,Result),
                  CompletedAt=CASE WHEN :status IN ('closed','ordered') THEN SYSDATETIME() ELSE CompletedAt END
              WHERE FollowUpId=:id
            """), {'status':status,'result':result,'id':followup_id})
        return jsonify({'success':True})
    except Exception as e:
        return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/followups/from-due', methods=['POST'])
def create_due_followup():
    try:
        ensure_tables()
        data=request.get_json(silent=True) or {}
        national=_clean(data.get('national_code')) or ''
        if not national: return jsonify({'success':False,'message':'کد ملی الزامی است'}),400
        with crm_engine.begin() as c:
            patient=c.execute(text("""
              SELECT TOP 1 PatientId,Mobile FROM dbo.PatientProfile
              WHERE NationalCode=:nat ORDER BY PatientId
            """), {'nat':national}).fetchone()
            if not patient:
                return jsonify({'success':False,'message':'پرونده بیمار در CRM پیدا نشد'}),404
            pid=patient._mapping['PatientId']
            fid=c.execute(text("""
              INSERT INTO dbo.PatientFollowUp
              (PatientId,CodeFacHeder,FollowUpType,Priority,DueDate,DueTime,AssignedUserId,Status,Phone,Description)
              OUTPUT INSERTED.FollowUpId
              VALUES(:pid,:fac,'reorder','high',:date,:time,NULL,'open',:phone,:desc)
            """), {
              'pid':pid,'fac':data.get('code_fac_heder'),'date':data.get('due_date'),
              'time':data.get('due_time'),'phone':data.get('mobile') or patient._mapping.get('Mobile'),
              'desc':data.get('description') or 'پیگیری تمدید/خرید مجدد دارو'
            }).scalar()
        return jsonify({'success':True,'followup_id':fid})
    except Exception as e:
        return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/followups/status-options', methods=['GET'])
def followup_status_options():
    try:
        ensure_tables()
        with crm_engine.connect() as c:
            rows=_rows(c.execute(text("""
              SELECT StatusCode,StatusName FROM dbo.PatientFollowUpStatus
              WHERE IsActive=1 ORDER BY SortOrder
            """)))
        return jsonify({'success':True,'data':rows})
    except Exception as e:
        return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/analytics/doctor-report', methods=['GET'])
def doctor_report():
    """گزارش پزشک در بازه زمانی؛ بدون اطلاعات پرداخت."""
    doctor_code = _clean(request.args.get('doctor_code')) or ''
    date_from = _clean(request.args.get('date_from')) or ''
    date_to = _clean(request.args.get('date_to')) or ''
    if not doctor_code:
        return jsonify({'success': False, 'message': 'پزشک را انتخاب کنید'}), 400

    where = ["CAST(h.CodeDr AS VARCHAR(30))=:doctor"]
    params = {'doctor': doctor_code}
    if date_from:
        where.append("h.DateNoskhe >= :date_from")
        params['date_from'] = date_from
    if date_to:
        where.append("h.DateNoskhe <= :date_to")
        params['date_to'] = date_to

    try:
        with engine.connect() as c:
            summary = _rows(c.execute(text(f"""
                SELECT
                    h.CodeDr AS DoctorCode,
                    MIN(d.NameDr) AS DoctorName,
                    COUNT(DISTINCT h.CodeFacHeder) AS PrescriptionCount,
                    COUNT(DISTINCT CASE
                        WHEN LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10
                        THEN LTRIM(RTRIM(h.ShomareMeli)) END) AS PatientCount,
                    SUM(ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0)) AS TotalAmount
                FROM dbo.FacHeder h
                LEFT JOIN (
                    SELECT CodeDr, MIN(NameDr) AS NameDr
                    FROM dbo.Dr
                    GROUP BY CodeDr
                ) d ON d.CodeDr=h.CodeDr
                WHERE {' AND '.join(where)}
                GROUP BY h.CodeDr
            """), params))

            invoices = _rows(c.execute(text(f"""
                SELECT
                    h.CodeFacHeder,
                    h.Sh_Noskhe,
                    h.DateNoskhe,
                    h.CreateDate,
                    LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) AS NationalCode,
                    LTRIM(RTRIM(ISNULL(h.BimarName,''))) AS PatientName,
                    h.CodeDr AS DoctorCode,
                    s.Sazeman AS InsuranceName,
                    ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0) AS TotalAmount
                FROM dbo.FacHeder h
                LEFT JOIN dbo.Sazeman s ON s.CodeSazeMan=h.CodeSazeMan
                WHERE {' AND '.join(where)}
                ORDER BY h.DateNoskhe DESC, h.CodeFacHeder DESC
            """), params))
        return jsonify({'success': True, 'summary': summary, 'invoices': invoices,
                        'filters': {'doctor_code': doctor_code, 'date_from': date_from, 'date_to': date_to}})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@patients_bp.route('/analytics/doctor-report/export', methods=['GET'])
def doctor_report_export():
    """خروجی Excel گزارش پزشک؛ دو شیت خلاصه و جزئیات نسخه‌ها."""
    doctor_code = _clean(request.args.get('doctor_code')) or ''
    date_from = _clean(request.args.get('date_from')) or ''
    date_to = _clean(request.args.get('date_to')) or ''
    if not doctor_code:
        return jsonify({'success': False, 'message': 'پزشک را انتخاب کنید'}), 400

    if openpyxl is None:
        return jsonify({
            'success': False,
            'message': 'خروجی اکسل در دسترس نیست: پکیج openpyxl روی سرور نصب/باندل نشده است.'
        }), 501

    where = ["CAST(h.CodeDr AS VARCHAR(30))=:doctor"]
    params = {'doctor': doctor_code}
    if date_from:
        where.append("h.DateNoskhe >= :date_from"); params['date_from'] = date_from
    if date_to:
        where.append("h.DateNoskhe <= :date_to"); params['date_to'] = date_to

    try:
        with engine.connect() as c:
            summary = _rows(c.execute(text(f"""
                SELECT h.CodeDr AS DoctorCode, MIN(d.NameDr) AS DoctorName,
                       COUNT(DISTINCT h.CodeFacHeder) AS PrescriptionCount,
                       COUNT(DISTINCT CASE WHEN LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10
                           THEN LTRIM(RTRIM(h.ShomareMeli)) END) AS PatientCount,
                       SUM(ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0)) AS TotalAmount
                FROM dbo.FacHeder h
                LEFT JOIN (SELECT CodeDr, MIN(NameDr) NameDr FROM dbo.Dr GROUP BY CodeDr) d ON d.CodeDr=h.CodeDr
                WHERE {' AND '.join(where)} GROUP BY h.CodeDr
            """), params))
            invoices = _rows(c.execute(text(f"""
                SELECT h.CodeFacHeder, h.Sh_Noskhe, h.DateNoskhe,
                       LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) AS NationalCode,
                       LTRIM(RTRIM(ISNULL(h.BimarName,''))) AS PatientName,
                       s.Sazeman AS InsuranceName,
                       ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0) AS TotalAmount
                FROM dbo.FacHeder h LEFT JOIN dbo.Sazeman s ON s.CodeSazeMan=h.CodeSazeMan
                WHERE {' AND '.join(where)} ORDER BY h.DateNoskhe DESC, h.CodeFacHeder DESC
            """), params))

        wb=openpyxl.Workbook()
        ws=wb.active; ws.title='خلاصه پزشک'
        headers=['کد پزشک','نام پزشک','تعداد نسخه','تعداد بیمار','مبلغ کل نسخه‌ها']
        ws.append(headers)
        for r in summary:
            ws.append([r.get('DoctorCode'),r.get('DoctorName'),r.get('PrescriptionCount'),r.get('PatientCount'),r.get('TotalAmount')])
        ws2=wb.create_sheet('جزئیات نسخه‌ها')
        headers2=['کد دیتابیس','شماره نسخه','تاریخ','کد ملی','نام بیمار','بیمه','مبلغ نسخه']
        ws2.append(headers2)
        for r in invoices:
            ws2.append([r.get('CodeFacHeder'),r.get('Sh_Noskhe'),r.get('DateNoskhe'),r.get('NationalCode'),r.get('PatientName'),r.get('InsuranceName'),r.get('TotalAmount')])
        for sheet in (ws,ws2):
            sheet.freeze_panes='A2'
            sheet.auto_filter.ref=sheet.dimensions
            for col in range(1,sheet.max_column+1):
                max_len=max(len(str(sheet.cell(row=row,column=col).value or '')) for row in range(1,min(sheet.max_row,100)+1))
                sheet.column_dimensions[get_column_letter(col)].width=min(max(max_len+2,12),35)
        for cell in ws['E'][1:]: cell.number_format='#,##0'
        for cell in ws2['G'][1:]: cell.number_format='#,##0'
        bio=BytesIO(); wb.save(bio); bio.seek(0)
        suffix=f"_{date_from}_{date_to}" if date_from or date_to else ''
        return send_file(bio, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                         as_attachment=True, download_name=f'doctor_report_{doctor_code}{suffix}.xlsx')
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@patients_bp.route('/options/doctors', methods=['GET'])
def doctor_options():
    try:
        q = _clean(request.args.get('q')) or ''
        limit = min(max(request.args.get('limit', 80, type=int), 1), 200)
        where = []
        params = {'limit': limit}
        if q:
            where.append("(ISNULL(d.NameDr,'') LIKE :q OR CAST(d.CodeTakh AS VARCHAR(50)) LIKE :q OR CAST(d.CodeDr AS VARCHAR(50)) LIKE :q)")
            params['q'] = f'%{q}%'
        sql = text(f"""SELECT TOP (:limit) d.CodeDr, MIN(d.NameDr) AS NameDr, MIN(d.CodeTakh) AS CodeTakh
            FROM dbo.Dr d {'WHERE ' + ' AND '.join(where) if where else ''}
            GROUP BY d.CodeDr ORDER BY MIN(d.NameDr)""")
        with engine.connect() as c: rows=_rows(c.execute(sql, params))
        return jsonify({'success':True,'data':rows})
    except Exception as e:return jsonify({'success':False,'message':str(e)}),500

@patients_bp.route('/options/insurances', methods=['GET'])
def insurance_options():
    try:
        with engine.connect() as c: rows=_rows(c.execute(text("SELECT CodeSazeMan,MIN(Sazeman) Sazeman FROM dbo.Sazeman GROUP BY CodeSazeMan ORDER BY MIN(Sazeman)")))
        return jsonify({'success':True,'data':rows})
    except Exception as e:return jsonify({'success':False,'message':str(e)}),500


@patients_bp.route('/setup', methods=['POST'])
def setup():
    try:
        ensure_tables()
        return jsonify({'success': True, 'message': 'جداول پرونده بیماران آماده شد'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@patients_bp.route('/search', methods=['GET'])
def search():
    q = _clean(request.args.get('q')) or ''
    limit = min(max(request.args.get('limit', 30, type=int), 1), 100)
    like = f'%{q}%'
    try:
        sql = text("""
        WITH B0 AS (
            SELECT LTRIM(RTRIM(ISNULL(CodeMeli,''))) AS NationalCode,
                   LTRIM(RTRIM(ISNULL(mobile,''))) AS Mobile,
                   NULLIF(LTRIM(RTRIM(name)),'') AS FirstName,
                   NULLIF(LTRIM(RTRIM(lname)),'') AS LastName,
                   NULLIF(LTRIM(RTRIM(BimarName)),'') AS BimarName,
                   IdBimar
            FROM dbo.Bimar
        ), B AS (
            SELECT NationalCode, MAX(NULLIF(Mobile,'')) AS Mobile,
                   MAX(FirstName) AS FirstName, MAX(LastName) AS LastName,
                   MAX(BimarName) AS BimarName, COUNT(*) AS LegacyCount,
                   COUNT(DISTINCT IdBimar) AS LegacyIds
            FROM B0
            WHERE LEN(NationalCode)=10 AND NationalCode NOT LIKE '%[^0-9]%'
              AND NationalCode <> REPLICATE(LEFT(NationalCode,1),10)
              AND (:q='' OR NationalCode LIKE :like OR Mobile LIKE :like OR FirstName LIKE :like OR LastName LIKE :like OR BimarName LIKE :like)
            GROUP BY NationalCode
        ), H AS (
            SELECT LTRIM(RTRIM(ISNULL(ShomareMeli,''))) AS NationalCode,
                   MAX(NULLIF(LTRIM(RTRIM(mobile)),'')) AS Mobile,
                   MAX(NULLIF(LTRIM(RTRIM(BimarName)),'')) AS HeaderName,
                   MAX(DateNoskhe) AS LastVisitDate,
                   COUNT(DISTINCT CodeFacHeder) AS VisitCount,
                   SUM(ISNULL(JamKolNoskhe,0)+ISNULL(EzafeDaryafty,0)+ISNULL(HaghFani,0)) AS TotalAmount,
                   SUM(ISNULL(JamKolPardakht,0)) AS PaidAmount,
                   SUM(CASE WHEN (ISNULL(JamKolNoskhe,0)+ISNULL(EzafeDaryafty,0)+ISNULL(HaghFani,0)-ISNULL(JamKolPardakht,0)) > 0
                            THEN (ISNULL(JamKolNoskhe,0)+ISNULL(EzafeDaryafty,0)+ISNULL(HaghFani,0)-ISNULL(JamKolPardakht,0)) ELSE 0 END) AS RemainAmount
            FROM dbo.FacHeder
            WHERE LEN(LTRIM(RTRIM(ISNULL(ShomareMeli,''))))=10
              AND LTRIM(RTRIM(ISNULL(ShomareMeli,''))) NOT LIKE '%[^0-9]%'
              AND LTRIM(RTRIM(ISNULL(ShomareMeli,''))) <> REPLICATE(LEFT(LTRIM(RTRIM(ISNULL(ShomareMeli,''))),1),10)
            GROUP BY LTRIM(RTRIM(ISNULL(ShomareMeli,'')))
        )
        SELECT TOP (:limit) B.NationalCode, COALESCE(H.Mobile,B.Mobile) AS Mobile,
               B.FirstName, B.LastName, COALESCE(H.HeaderName,B.BimarName) AS BimarName,
               B.LegacyCount, B.LegacyIds, H.LastVisitDate,
               ISNULL(H.VisitCount,0) AS VisitCount, ISNULL(H.TotalAmount,0) AS TotalAmount,
               0 AS _CRM_PaymentHidden
        FROM B LEFT JOIN H ON H.NationalCode=B.NationalCode
        ORDER BY ISNULL(H.LastVisitDate,0) DESC, B.LastName, B.FirstName
        """)
        with engine.connect() as conn:
            data = _rows(conn.execute(sql, {'q': q, 'like': like, 'limit': limit}))
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@patients_bp.route('/profile', methods=['GET'])
def profile():
    national = _clean(request.args.get('national_code'))
    mobile = _clean(request.args.get('mobile'))
    if not national and not mobile:
        return jsonify({'success': False, 'message': 'کد ملی یا موبایل الزامی است'}), 400
    try:
        params = {'national': national or '', 'mobile': mobile or ''}
        with crm_engine.connect() as crm_conn:
            base = crm_conn.execute(text('''
                SELECT TOP 1
                    p.PatientId, p.NationalCode, p.Mobile, p.FirstName, p.LastName,
                    p.FatherName, p.Gender, p.BirthDate, p.IsLoyal, p.LoyaltyScore, p.Notes
                FROM dbo.PatientProfile p
                WHERE (:national <> '' AND p.NationalCode = :national)
                   OR (:mobile <> '' AND p.Mobile = :mobile)
                ORDER BY p.PatientId
            '''), params).fetchone()

        followups = []
        if base:
            with crm_engine.connect() as crm_conn:
                followups = _rows(crm_conn.execute(text('''
                    SELECT TOP 50 FollowUpId, CodeFacHeder, FollowUpType, Priority, DueDate,
                           DueTime, Status, Phone, Result, Description, CreatedAt, CompletedAt
                    FROM dbo.PatientFollowUp WHERE PatientId=:pid ORDER BY FollowUpId DESC
                '''), {'pid': base._mapping['PatientId']}))

        with engine.connect() as conn:
            legacy = _rows(conn.execute(text('''
                SELECT DISTINCT IdBimar, LTRIM(RTRIM(CodeMeli)) AS NationalCode,
                       LTRIM(RTRIM(mobile)) AS Mobile, name, lname, BimarName, ShDaftarcheh
                FROM dbo.Bimar
                WHERE (:national <> '' AND LTRIM(RTRIM(CodeMeli)) = :national)
                   OR (:mobile <> '' AND LTRIM(RTRIM(mobile)) = :mobile)
                ORDER BY IdBimar
            '''), params))

            # هدرهای فاکتور با کد ملی یا موبایل؛ در صورت وجود کد ملی اولویت با آن است.
            invoices = _rows(conn.execute(text('''
                SELECT TOP 100
                    h.CodeFacHeder, h.Sh_Noskhe, h.ShomareMeli, h.mobile, h.BimarName,
                    h.CodeDr, h.CodeSazeMan, h.DateNoskhe, h.CreateDate,
                    h.JamKolNoskhe, h.EzafeDaryafty, h.HaghFani, h.Taeed, h.SabtShod,
                    h.WebTrackingCode, h.trackingCode, h.codepigiri,
                    s.Sazeman
                FROM dbo.FacHeder h
                LEFT JOIN dbo.Sazeman s ON s.CodeSazeMan = h.CodeSazeMan
                WHERE (:national <> '' AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) = :national)
                   OR (:mobile <> '' AND LTRIM(RTRIM(ISNULL(h.mobile,''))) = :mobile)
                ORDER BY h.CodeFacHeder DESC
            '''), params))

            code_headers = [x['CodeFacHeder'] for x in invoices]
            items = []
            if code_headers:
                items = _rows(conn.execute(text('''
                    SELECT TOP 1000
                        r.CodeFacHeder, r.CodeRadifFac, r.Code AS DrugCode,
                        r.Ted, r.tedroz, r.TimesAday, r.Dose, r.Repeat, r.Sharh,
                        r.EnghezaShamsi, r.EnghezaMiladi,
                        k.FaName, k.EnName, k.GenCode, k.GenName, k.Dooz, k.shape, k.Vahed
                    FROM dbo.FacRadif r
                    LEFT JOIN dbo.Kala k ON k.Code = r.Code
                    WHERE r.CodeFacHeder IN :codes
                    ORDER BY r.CodeFacHeder DESC, r.CodeRadifFac
                ''').bindparams(bindparam('codes', expanding=True)), {'codes': code_headers}))

            doctors = _rows(conn.execute(text('''
                SELECT DISTINCT h.CodeDr, d.Mama AS DoctorMama, d.NameDr, d.CodeTakh
                FROM dbo.FacHeder h
                INNER JOIN dbo.Dr d ON d.CodeDr = h.CodeDr
                WHERE h.CodeDr IS NOT NULL
                  AND ((:national <> '' AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) = :national)
                    OR (:mobile <> '' AND LTRIM(RTRIM(ISNULL(h.mobile,''))) = :mobile))
                ORDER BY h.CodeDr, d.Mama
            '''), params))

            insurances = _rows(conn.execute(text('''
                SELECT TOP 20
                    h.CodeSazeMan, s.Sazeman, COUNT(DISTINCT h.CodeFacHeder) AS VisitCount,
                    SUM(ISNULL(h.JamKolNoskhe,0)) AS TotalAmount
                FROM dbo.FacHeder h
                LEFT JOIN dbo.Sazeman s ON s.CodeSazeMan = h.CodeSazeMan
                WHERE ((:national <> '' AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) = :national)
                    OR (:mobile <> '' AND LTRIM(RTRIM(ISNULL(h.mobile,''))) = :mobile))
                GROUP BY h.CodeSazeMan, s.Sazeman
                ORDER BY VisitCount DESC
            '''), params))

        invoice_map = {x['CodeFacHeder']: [] for x in invoices}
        for item in items:
            invoice_map.setdefault(item['CodeFacHeder'], []).append(item)
        for inv in invoices:
            inv['items'] = invoice_map.get(inv['CodeFacHeder'], [])
            gross = float(inv.get('JamKolNoskhe') or 0) + float(inv.get('EzafeDaryafty') or 0) + float(inv.get('HaghFani') or 0)
            inv['gross_amount'] = gross

        total = sum(float(x.get('gross_amount') or 0) for x in invoices)
        result = {
            'profile': dict(base._mapping) if base else None,
            'identity': {
                'national_code': national,
                'mobile': mobile,
                'matching': 'national_code' if _valid_national(national) else 'mobile'
            },
            'legacy': legacy,
            'invoices': invoices,
            'doctors': doctors,
            'insurances': insurances,
            'followups': followups,
            'stats': {
                'visit_count': len(invoices),
                'total_amount': total,
                'drug_count': len(items)
            }
        }
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@patients_bp.route('/profile', methods=['POST'])
def create_or_update_profile():
    data = request.get_json(silent=True) or {}
    national = _clean(data.get('national_code'))
    mobile = _clean(data.get('mobile'))
    if not national and not mobile:
        return jsonify({'success': False, 'message': 'کد ملی یا موبایل الزامی است'}), 400
    try:
        ensure_tables()
        with crm_engine.begin() as conn:
            row = conn.execute(text('''
                SELECT TOP 1 PatientId FROM dbo.PatientProfile
                WHERE (:national <> '' AND NationalCode=:national)
                   OR (:mobile <> '' AND Mobile=:mobile)
                ORDER BY PatientId
            '''), {'national': national or '', 'mobile': mobile or ''}).fetchone()
            fields = {
                'national': national,
                'mobile': mobile,
                'first': _clean(data.get('first_name')),
                'last': _clean(data.get('last_name')),
                'father': _clean(data.get('father_name')),
                'gender': _clean(data.get('gender')),
                'birth': _clean(data.get('birth_date')),
                'loyal': 1 if data.get('is_loyal') else 0,
                'score': float(data.get('loyalty_score') or 0),
                'notes': _clean(data.get('notes'))
            }
            if row:
                pid = row._mapping['PatientId']
                conn.execute(text('''UPDATE dbo.PatientProfile SET
                    NationalCode=COALESCE(NULLIF(:national,''),NationalCode),
                    Mobile=COALESCE(NULLIF(:mobile,''),Mobile),
                    FirstName=COALESCE(NULLIF(:first,''),FirstName),
                    LastName=COALESCE(NULLIF(:last,''),LastName),
                    FatherName=COALESCE(NULLIF(:father,''),FatherName),
                    Gender=COALESCE(NULLIF(:gender,''),Gender),
                    BirthDate=COALESCE(NULLIF(:birth,''),BirthDate),
                    IsLoyal=:loyal, LoyaltyScore=:score, Notes=:notes, UpdatedAt=SYSDATETIME()
                    WHERE PatientId=:pid'''), {**fields, 'pid': pid})
            else:
                pid = conn.execute(text('''INSERT INTO dbo.PatientProfile
                    (NationalCode,Mobile,FirstName,LastName,FatherName,Gender,BirthDate,IsLoyal,LoyaltyScore,Notes)
                    OUTPUT INSERTED.PatientId
                    VALUES (:national,NULLIF(:mobile,''),:first,:last,:father,:gender,:birth,:loyal,:score,:notes)'''), fields).scalar()
        return jsonify({'success': True, 'patient_id': pid})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@patients_bp.route('/followups', methods=['GET', 'POST'])
def followups():
    try:
        ensure_tables()
        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            pid = data.get('patient_id')
            if not pid:
                return jsonify({'success': False, 'message': 'patient_id الزامی است'}), 400
            with crm_engine.begin() as conn:
                fid = conn.execute(text('''INSERT INTO dbo.PatientFollowUp
                    (PatientId,CodeFacHeder,FollowUpType,Priority,DueDate,DueTime,AssignedUserId,Status,Phone,Description)
                    OUTPUT INSERTED.FollowUpId
                    VALUES (:pid,:invoice,:type,:priority,:date,:time,:user,:status,:phone,:description)'''), {
                    'pid': pid, 'invoice': data.get('code_fac_heder'), 'type': data.get('type','general'),
                    'priority': data.get('priority','normal'), 'date': data.get('due_date'), 'time': data.get('due_time'),
                    'user': data.get('assigned_user_id'), 'status': 'open', 'phone': data.get('phone'), 'description': data.get('description')
                }).scalar()
            return jsonify({'success': True, 'followup_id': fid})

        status = _clean(request.args.get('status')) or 'open'
        with crm_engine.connect() as conn:
            data = _rows(conn.execute(text('''
                SELECT TOP 200 f.*, p.NationalCode, p.Mobile, p.FirstName, p.LastName
                FROM dbo.PatientFollowUp f
                INNER JOIN dbo.PatientProfile p ON p.PatientId=f.PatientId
                WHERE (:status='' OR f.Status=:status)
                ORDER BY CASE WHEN f.Priority='urgent' THEN 0 WHEN f.Priority='high' THEN 1 ELSE 2 END, f.DueDate, f.FollowUpId DESC
            '''), {'status': status}))
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500



@patients_bp.route('/segments', methods=['GET'])
def patient_segments():
    """بخش‌بندی حرفه‌ای بیماران؛ فقط بیماران دارای کد ملی معتبر نمایش داده می‌شوند."""
    kind = (_clean(request.args.get('kind')) or 'today').lower()
    limit = min(max(request.args.get('limit', 50, type=int), 1), 200)
    today = _clean(request.args.get('date')) or ''
    valid_nat = "LEN(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))))=10 AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) NOT LIKE '%[^0-9]%' AND LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))) <> REPLICATE(LEFT(LTRIM(RTRIM(ISNULL(h.ShomareMeli,''))),1),10)"
    gross = "(ISNULL(h.JamKolNoskhe,0)+ISNULL(h.EzafeDaryafty,0)+ISNULL(h.HaghFani,0))"
    remain = f"CASE WHEN ({gross}-ISNULL(h.JamKolPardakht,0)) > 0 THEN ({gross}-ISNULL(h.JamKolPardakht,0)) ELSE 0 END"
    try:
        if kind == 'today':
            if not today.isdigit():
                return jsonify({'success': False, 'message': 'تاریخ شمسی معتبر ارسال نشده است'}), 400
            sql = text(f"""
                SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) AS NationalCode,
                    MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) AS Mobile,
                    MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) AS PatientName,
                    COUNT(DISTINCT h.CodeFacHeder) AS VisitCount, SUM({gross}) AS TotalAmount,
                    SUM(ISNULL(h.JamKolPardakht,0)) AS PaidAmount, SUM({remain}) AS RemainAmount,
                    MAX(h.DateNoskhe) AS LastVisitDate
                FROM dbo.FacHeder h WHERE h.DateNoskhe=:today AND {valid_nat}
                GROUP BY LTRIM(RTRIM(h.ShomareMeli)) ORDER BY MAX(h.CodeFacHeder) DESC
            """)
            params={'today':today,'limit':limit}
        elif kind == 'frequent':
            sql=text(f"""
                SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) AS NationalCode,
                    MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) AS Mobile,
                    MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) AS PatientName,
                    COUNT(DISTINCT h.CodeFacHeder) AS VisitCount, SUM({gross}) AS TotalAmount,
                    SUM(ISNULL(h.JamKolPardakht,0)) AS PaidAmount, SUM({remain}) AS RemainAmount,
                    MAX(h.DateNoskhe) AS LastVisitDate
                FROM dbo.FacHeder h WHERE {valid_nat}
                GROUP BY LTRIM(RTRIM(h.ShomareMeli))
                ORDER BY COUNT(DISTINCT h.CodeFacHeder) DESC, SUM({gross}) DESC
            """)
            params={'limit':limit}
        elif kind == 'top_spenders':
            sql=text(f"""
                SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) AS NationalCode,
                    MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) AS Mobile,
                    MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) AS PatientName,
                    COUNT(DISTINCT h.CodeFacHeder) AS VisitCount, SUM({gross}) AS TotalAmount,
                    SUM(ISNULL(h.JamKolPardakht,0)) AS PaidAmount, SUM({remain}) AS RemainAmount,
                    MAX(h.DateNoskhe) AS LastVisitDate
                FROM dbo.FacHeder h WHERE {valid_nat}
                GROUP BY LTRIM(RTRIM(h.ShomareMeli)) ORDER BY SUM({gross}) DESC
            """)
            params={'limit':limit}
        elif kind == 'debtors':
            sql=text(f"""
                SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) AS NationalCode,
                    MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) AS Mobile,
                    MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) AS PatientName,
                    COUNT(DISTINCT h.CodeFacHeder) AS VisitCount, SUM({gross}) AS TotalAmount,
                    SUM(ISNULL(h.JamKolPardakht,0)) AS PaidAmount, SUM({remain}) AS RemainAmount,
                    COUNT(DISTINCT CASE WHEN {remain} > 0 THEN h.CodeFacHeder END) AS UnpaidInvoiceCount,
                    MAX(h.DateNoskhe) AS LastVisitDate
                FROM dbo.FacHeder h WHERE {valid_nat}
                GROUP BY LTRIM(RTRIM(h.ShomareMeli)) HAVING SUM({remain}) > 0
                ORDER BY SUM({remain}) DESC
            """)
            params={'limit':limit}
        elif kind == 'inactive':
            sql=text(f"""
                SELECT TOP (:limit) LTRIM(RTRIM(h.ShomareMeli)) AS NationalCode,
                    MAX(NULLIF(LTRIM(RTRIM(h.mobile)),'')) AS Mobile,
                    MAX(NULLIF(LTRIM(RTRIM(h.BimarName)),'')) AS PatientName,
                    COUNT(DISTINCT h.CodeFacHeder) AS VisitCount, SUM({gross}) AS TotalAmount,
                    SUM(ISNULL(h.JamKolPardakht,0)) AS PaidAmount, SUM({remain}) AS RemainAmount,
                    MAX(h.DateNoskhe) AS LastVisitDate
                FROM dbo.FacHeder h WHERE {valid_nat}
                GROUP BY LTRIM(RTRIM(h.ShomareMeli)) HAVING COUNT(DISTINCT h.CodeFacHeder)>=2
                ORDER BY MAX(h.DateNoskhe) ASC
            """)
            params={'limit':limit}
        else:
            return jsonify({'success': False, 'message': 'بخش‌بندی نامعتبر است'}), 400
        with engine.connect() as conn:
            rows = _rows(conn.execute(sql, params))
        for x in rows:
            x['RemainAmount'] = float(x.get('RemainAmount') or 0)
        return jsonify({'success': True, 'kind': kind, 'data': rows})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@patients_bp.route('/sync', methods=['POST'])
def sync_patient_visits():
    """همگام‌سازی داده‌های Legacy از دیتابیس عملیاتی به ShahabDRG."""
    try:
        ensure_tables()
        # دیتابیس Legacy فقط خوانده می‌شود.
        with engine.connect() as source_conn:
            rows = _rows(source_conn.execute(text("""
                SELECT TOP 5000 h.CodeFacHeder,h.Sh_Noskhe,h.ShomareMeli,h.mobile,h.BimarName,h.DateNoskhe,h.CreateDate,
                       h.CodeDr,h.CodeSazeMan,h.JamKolNoskhe,h.EzafeDaryafty,h.HaghFani,h.JamKolPardakht,s.Sazeman
                FROM dbo.FacHeder h LEFT JOIN dbo.Sazeman s ON s.CodeSazeMan=h.CodeSazeMan
                WHERE (NULLIF(LTRIM(RTRIM(h.ShomareMeli)),'') IS NOT NULL
                    OR NULLIF(LTRIM(RTRIM(h.mobile)),'') IS NOT NULL)
                ORDER BY h.CodeFacHeder DESC
            """)))

        created = 0
        visits = 0
        with crm_engine.begin() as crm_conn:
            for r in rows:
                nat = _clean(r['ShomareMeli'])
                mob = _clean(r['mobile'])
                nat_match = nat if _valid_national(nat) else None
                mob_match = mob if _valid_mobile(mob) else None
                if not nat_match and not mob_match:
                    continue

                patient = crm_conn.execute(text("""
                    SELECT TOP 1 PatientId FROM dbo.PatientProfile
                    WHERE (:nat <> '' AND NationalCode=:nat)
                       OR (:mob <> '' AND Mobile=:mob)
                    ORDER BY CASE WHEN :nat <> '' AND NationalCode=:nat THEN 0 ELSE 1 END, PatientId
                """), {'nat': nat_match or '', 'mob': mob_match or ''}).fetchone()

                parts = (_clean(r['BimarName']) or '').split()
                first = parts[0] if parts else None
                last = ' '.join(parts[1:]) if len(parts) > 1 else None

                if patient:
                    pid = patient._mapping['PatientId']
                    crm_conn.execute(text("""
                        UPDATE dbo.PatientProfile SET
                            NationalCode=COALESCE(NULLIF(:nat,''),NationalCode),
                            Mobile=COALESCE(NULLIF(:mob,''),Mobile),
                            FirstName=COALESCE(NULLIF(:first,''),FirstName),
                            LastName=COALESCE(NULLIF(:last,''),LastName),
                            UpdatedAt=SYSDATETIME()
                        WHERE PatientId=:pid
                    """), {'nat': nat_match, 'mob': mob_match, 'first': first, 'last': last, 'pid': pid})
                else:
                    pid = crm_conn.execute(text("""
                        INSERT INTO dbo.PatientProfile(NationalCode,Mobile,FirstName,LastName)
                        OUTPUT INSERTED.PatientId
                        VALUES(:nat,:mob,:first,:last)
                    """), {'nat': nat_match, 'mob': mob_match, 'first': first, 'last': last}).scalar()
                    created += 1

                gross = float(r['JamKolNoskhe'] or 0) + float(r.get('EzafeDaryafty') or 0) + float(r.get('HaghFani') or 0)
                crm_conn.execute(text("""
                    IF EXISTS (SELECT 1 FROM dbo.PatientVisit WHERE PatientId=:pid AND CodeFacHeder=:fac)
                        UPDATE dbo.PatientVisit SET ShNoskhe=:sh, VisitDate=:date, CreateDate=:createdate,
                            CodeDr=:dr, CodeSazeMan=:org, InsuranceName=:ins,
                            TotalAmount=:total, PaidAmount=:paid WHERE PatientId=:pid AND CodeFacHeder=:fac;
                    ELSE
                        INSERT INTO dbo.PatientVisit
                            (PatientId,CodeFacHeder,ShNoskhe,VisitDate,CreateDate,CodeDr,CodeSazeMan,InsuranceName,TotalAmount,PaidAmount)
                        VALUES
                            (:pid,:fac,:sh,:date,:createdate,:dr,:org,:ins,:total,:paid)
                """), {
                    'pid': pid, 'fac': r['CodeFacHeder'], 'sh': r['Sh_Noskhe'], 'date': r['DateNoskhe'],
                    'createdate': r['CreateDate'], 'dr': r['CodeDr'], 'org': r['CodeSazeMan'],
                    'ins': r['Sazeman'], 'total': gross, 'paid': r['JamKolPardakht']
                })
                visits += 1

        return jsonify({
            'success': True,
            'crm_database': CRM_DB_NAME,
            'created_profiles': created,
            'processed_visits': visits
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
