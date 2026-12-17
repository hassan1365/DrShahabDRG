# backend/models/users.py

from database import Base
from sqlalchemy import Column, Integer, String, DateTime


class Users(Base):
    __tablename__ = 'Users'
    __table_args__ = {'schema': 'dbo'}

    Id = Column(Integer, primary_key=True)
    UserName = Column(String(50))
    Sandogh = Column(Integer)
    AnbCode = Column(String(50))
    Pass = Column(String(50))
    TimeU = Column(DateTime)
    Dateu = Column(Integer)
    Lname = Column(String(100))
    UserGroup = Column(String(50))
    IdBk2 = Column(Integer)
    State = Column(Integer)
    Active = Column(Integer)
    CodeGroup = Column(Integer)
    fname = Column(String(100))
    nationalcode = Column(String(20))