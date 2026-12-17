# backend/models/sandogh.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy.schema import FetchedValue


class Sandogh(Base):
    __tablename__ = 'Sandogh'
    __table_args__ = {'schema': 'dbo'}

    Sandogh = Column(Integer, primary_key=True)
    Sh_Noskhe = Column(Integer)
    JamKolPardakht = Column(Float)
    Mablagh = Column(Float)
    UserId = Column(Integer)
    KheyrieCode = Column(Integer)
    CodeMasolFani = Column(Integer)
    State = Column(Integer)
    DateDaryaft = Column(Integer)
    TimeSandogh = Column(DateTime)
    NskCode = Column(Integer)
    MablaghBaKart = Column(Float)
    CodeMasolFani2 = Column(Integer)
    vip = Column(Integer)
    GiftBox = Column(Integer)
    NotTakhfif = Column(Integer)
    Toziht = Column(String(500))
    sanad_no = Column(Integer)
    rang = Column(Integer)
    # ترکیب FetchedValue با info برای جلوگیری از OUTPUT
    CodeUser = Column(Integer, FetchedValue(), info={'omit_from_insert': True})
    NoePardakht = Column(Integer)