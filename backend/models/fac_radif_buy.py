# backend/models/fac_radif_buy.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean


class FacRadifBuy(Base):
    __tablename__ = 'Fac_Radif'
    __table_args__ = {'schema': 'dbo'}

    Id = Column(Integer, primary_key=True)
    Filter = Column(Integer)
    KalaCode = Column(String(50))
    State = Column(Integer)
    Radif = Column(Integer)
    Ted = Column(Integer)
    TedKol = Column(Integer)
    Sharh = Column(String(500))
    GhJoje = Column(Float)
    Tkhfif = Column(Float)
    JamRadif = Column(Float)
    AnbCode = Column(String(50))
    AvrjGh = Column(Float)
    GhKarid = Column(Float)
    Tk = Column(Integer)
    sod = Column(Float)
    Total = Column(Float)
    Mande = Column(Integer)
    ResState = Column(Integer)
    ResNo = Column(String(50))
    serial = Column(String(50))
    Exp = Column(String(20))
    maliat = Column(Float)
    avarez = Column(Float)
    ghMasraf = Column(Float)
    tedJoze = Column(Integer)
    tedDarKol = Column(Integer)
    tedBaste = Column(Integer)
    EnghezaShamsi = Column(String(20))
    EnghezaMiladi = Column(DateTime)
    Sefaresh_Id = Column(Integer)
    IdRadifResid = Column(Integer)
    insert_date = Column(DateTime)
    codeuser = Column(Integer)
    fiTakhfif = Column(Float)
    FiKharid = Column(Float)
    oldMaliat = Column(Float)
    MaliatValue = Column(Float)

    def to_dict(self):
        return {
            'Id': self.Id,
            'KalaCode': self.KalaCode,
            'Ted': self.Ted or 0,
            'GhKarid': float(self.GhKarid) if self.GhKarid else 0,
            'JamRadif': float(self.JamRadif) if self.JamRadif else 0,
            'sod': float(self.sod) if self.sod else 0,
            'Exp': self.Exp,
            'Sharh': self.Sharh
        }