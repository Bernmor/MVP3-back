from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Date
from datetime import datetime
from models import Base


class MovieNote(Base):
    __tablename__ = 'movie_notes'

    id = Column('pk_movie_notes', Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.pk_users'), nullable=False, index=True)

    movie_title = Column(String(200), nullable=False)
    director = Column(String(200), nullable=False)
    genre = Column(String(100), nullable=False)
    rating = Column(Integer, nullable=False)
    notes = Column(String(2000), nullable=False)
    watch_date = Column(Date, nullable=False)

    date_added = Column(DateTime, default=datetime.now, nullable=False)
    updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def __init__(
        self,
        user_id: int,
        movie_title: str,
        director: str,
        genre: str,
        rating: int,
        notes: str,
        watch_date: datetime,
    ) -> None:
        self.user_id = user_id
        self.movie_title = movie_title
        self.director = director
        self.genre = genre
        self.rating = rating
        self.notes = notes
        self.watch_date = watch_date


