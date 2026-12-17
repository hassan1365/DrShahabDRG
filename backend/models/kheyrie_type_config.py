# backend/models/kheyrie.py

from database import Base
from sqlalchemy import Column, Integer, String


class Kheyrie(Base):
    __tablename__ = 'Kheyrie'
    __table_args__ = {'schema': 'dbo'}

    KheyrieCode = Column(Integer, primary_key=True)
    Kheyrie = Column(String(200))