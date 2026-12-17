# backend/models/poslog.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, BigInteger


class PosLog(Base):
    __tablename__ = 'PosLog'
    __table_args__ = {'schema': 'dbo'}

    id = Column(Integer, primary_key=True)
    typepos = Column(String(50))
    PurchaseID = Column(String(50))
    comip = Column(String(20))
    Amount = Column(Float)
    TERMINAL_ID = Column(String(50))
    RESPONSE_CODE = Column(String(10))
    RESPONSE_Meesage = Column(String(200))
    CARD_NUMBER_MASK = Column(String(50))
    AFFECTIVE_AMOUNT = Column(Float)
    TRANSACTION_DATE = Column(String(20))
    TRACE_NUMBER = Column(String(50))
    REFERENCE_NUMBER = Column(String(50))
    created_at = Column(DateTime)
    sh_SHFactor = Column(BigInteger)
    deleted_at = Column(DateTime)
    state = Column(Integer)