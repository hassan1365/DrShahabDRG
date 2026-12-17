# backend/models/posinfo.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, BigInteger


class PosInfo(Base):
    __tablename__ = 'POSINFO'
    __table_args__ = {'schema': 'dbo'}

    ID = Column(Integer, primary_key=True)
    IdOld = Column(Integer)
    Sh_noskhe = Column(BigInteger)
    Noe = Column(Integer)
    CardNumber = Column(String(50))
    TerminalID = Column(String(50))
    MerchantID = Column(String(50))
    Amount = Column(Float)
    Err_No = Column(String(10))
    SystemErrorNo = Column(String(10))
    SystemErrorDesc = Column(String(200))
    BatchNo = Column(String(50))
    ResponsCode = Column(String(10))
    ApprovalCode = Column(String(50))
    RetAmount = Column(Float)
    TraceNo = Column(String(50))
    ReferenceNo = Column(String(50))
    TransTime = Column(String(20))
    DatePost = Column(DateTime)
    IdSandogh = Column(Integer)
    UserId = Column(Integer)