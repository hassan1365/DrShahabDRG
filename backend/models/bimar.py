# backend/models/bimar.py

from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime


class Bimar(Base):
    __tablename__ = 'Bimar'
    __table_args__ = {'schema': 'dbo'}

    CodeSazeMan = Column(Integer, primary_key=True)
    ShDaftarcheh = Column(String(50))
    BimarName = Column(String(200))
    Adress = Column(String(500))
    CodeMeli = Column(String(20))
    mobile = Column(String(20))
    name = Column(String(50))
    lname = Column(String(50))
    Tel = Column(String(20))
    jensiat = Column(Integer)

    def to_dict(self):
        return {
            'CodeSazeMan': self.CodeSazeMan,
            'BimarName': self.BimarName,
            'CodeMeli': self.CodeMeli,
            'mobile': self.mobile,
            'name': self.name,
            'lname': self.lname,
            'ShDaftarcheh': self.ShDaftarcheh
        }