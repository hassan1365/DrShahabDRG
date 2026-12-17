# backend/models/mojodi.py

from database import Base
from sqlalchemy import Column, String, Integer


class Mojodi(Base):
    __tablename__ = 'Mojodi'
    __table_args__ = {'schema': 'dbo'}

    AnbCode = Column(String(50), primary_key=True)
    Code = Column(String(50), primary_key=True)
    Mojodi = Column(Integer)