# backend/models/fac_heder_buy.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, BigInteger


class FacHederBuy(Base):
    __tablename__ = 'Fac_Heder'
    __table_args__ = {'schema': 'dbo'}

    idf = Column(Integer, primary_key=True)
    Code = Column(String(50))
    State = Column(Integer)
    Date_Fac = Column(Integer)  # تاریخ به صورت int
    Code_M = Column(Integer)  # کد تأمین‌کننده
    Takhfif = Column(Float)
    Ranande_Code = Column(Integer)
    Sharh = Column(String(500))
    Vizitor_code = Column(Integer)
    Sh_sanad = Column(String(50))
    Noesand = Column(Integer)
    Sh_Fac_Old = Column(String(50))
    HBarbary = Column(Float)
    HAvarez = Column(Float)
    HMaliat = Column(Float)
    Anb_Code = Column(String(50))
    HedChap = Column(Integer)
    IdUser = Column(Integer)
    JamFac = Column(Float)
    JamKhales = Column(Float)
    STed = Column(Integer)
    PerViz = Column(Float)
    DateTasvieh = Column(Integer)
    SabtShod = Column(Integer)
    Type = Column(Integer)
    AnbCodeIn = Column(String(50))
    CodeNew = Column(String(50))
    StateNew = Column(Integer)
    CodeLink = Column(Integer)
    ArzeshAfzodeh = Column(Float)
    ShFacMoshatri = Column(String(50))
    date_sabt = Column(Integer)
    codeuser = Column(Integer)
    MoafAzMaliat = Column(Boolean)
    TakhfifRadif = Column(Float)
    TakhfifHeader = Column(Float)
    CreateDate = Column(DateTime)
    RadifLoked = Column(Boolean)
    idGroup = Column(Integer)
    handly_tax = Column(Float)

    def to_dict(self):
        return {
            'idf': self.idf,
            'Code': self.Code,
            'State': self.State,
            'Date_Fac': self.convert_date(self.Date_Fac),
            'Code_M': self.Code_M,
            'JamFac': float(self.JamFac) if self.JamFac else 0,
            'JamKhales': float(self.JamKhales) if self.JamKhales else 0,
            'SabtShod': self.SabtShod,
            'CreateDate': self.CreateDate.strftime('%Y-%m-%d %H:%M') if self.CreateDate else None
        }

    @staticmethod
    def convert_date(date_int):
        if date_int:
            date_str = str(date_int)
            if len(date_str) == 8:
                return f"{date_str[:4]}/{date_str[4:6]}/{date_str[6:8]}"
            return date_str
        return None