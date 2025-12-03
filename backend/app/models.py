from sqlalchemy import Column, Integer, String, Date
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class SalesData(Base):
    __tablename__ = "salesdata"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False)
    sales = Column(Integer, nullable=False)
    customers = Column(Integer, nullable=False)
    region = Column(String, nullable=True)
    product = Column(String, nullable=True)
