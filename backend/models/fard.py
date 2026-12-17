# backend/models/fard.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, Boolean


class Fard(Base):
    __tablename__ = 'Fard'
    __table_args__ = {'schema': 'dbo'}

    Codek = Column(Integer, primary_key=True)
    Codem = Column(String(50))
    Name = Column(String(200))
    Adress = Column(String(500))
    Store = Column(String(200))
    Tel = Column(String(20))
    Tel2 = Column(String(20))
    Mob = Column(String(20))
    co = Column(String(100))
    BankCode1 = Column(String(50))
    BankCode2 = Column(String(50))
    CodeViz = Column(Integer)
    PerViz = Column(Float)
    Emza = Column(String(100))
    Sharcode = Column(String(50))
    Fax = Column(String(20))
    EtebarMax = Column(Float)
    BadHesabi = Column(Float)
    Noe = Column(Integer)
    MandeHesab = Column(Float)
    st = Column(Boolean)
    Mohlat = Column(Integer)
    Moref = Column(String(100))
    Sharh = Column(String(500))
    Peygham = Column(String(500))
    Rang = Column(Integer)
    CodePosti = Column(String(20))
    CodeMeli = Column(String(20))
    CodeEghtesadi = Column(String(20))
    Takhfif = Column(Float)
    Sherkat = Column(String(200))
    TtmNoeShakhs = Column(Integer)
    TtmName = Column(String(50))
    TtmLname = Column(String(50))
    TtmCodeMeli = Column(String(20))
    TtmCodeEghtesadi = Column(String(20))
    TtmAddrress = Column(String(500))
    TtmOstan = Column(String(50))
    TtmShahrestan = Column(String(50))
    TtmCodeTel = Column(String(20))
    TtmTel = Column(String(20))
    TtmCodePosti = Column(String(20))

    def to_dict(self):
        return {
            'Codek': self.Codek,
            'Name': self.Name,
            'CodeMeli': self.CodeMeli,
            'Tel': self.Tel,
            'Adress': self.Adress,
            'Store': self.Store,
            'Takhfif': float(self.Takhfif) if self.Takhfif else 0
        }