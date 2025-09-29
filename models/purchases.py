from sqlalchemy import Column, Integer, String, ForeignKey, Text, DateTime, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from models import Base

class Purchase(Base):
    __tablename__ = 'purchases'
    id = Column("pk_purchases", Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.pk_users'), nullable=True)
    movie_id = Column(String(50), nullable=False)
    title = Column(String(200), nullable=False)
    overview = Column(Text)
    release_date = Column(String(20))
    poster_path = Column(String(200))
    genres = Column(String(500))
    price = Column(Float, nullable=False)
    delivery_fee = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False)
    cep = Column(String(10))
    address = Column(String(500))
    city = Column(String(100))
    state = Column(String(50))
    uf = Column(String(2))
    purchase_date = Column(DateTime, default=datetime.now)

    user = relationship('User', backref='purchases')
 