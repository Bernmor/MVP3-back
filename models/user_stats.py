from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Float
from datetime import datetime, timedelta
from collections import Counter
from models import Base
from models.user_movies import UserMovie
from schemas import UserStatsSchema


class UserStats(Base):
    __tablename__ = 'user_stats'

    id = Column("pk_user_stats", Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.pk_users'), nullable=False, unique=True)

    total_watched = Column(Integer, default=0, nullable=False)
    watched_this_week = Column(Integer, default=0, nullable=False)
    watched_this_month = Column(Integer, default=0, nullable=False)
    average_rating = Column(Float, default=0.0, nullable=False)
    favorite_genres = Column(String(2000), nullable=True)  # JSON string of [{genre, count}]
    total_watchlist = Column(Integer, default=0, nullable=False)
    most_productive_day = Column(String(32), default='', nullable=False)
    rated_movies = Column(Integer, default=0, nullable=False)

    updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    @classmethod
    def compute_for_user(cls, session, user_id: int) -> UserStatsSchema:
        now = datetime.now()
        one_week_ago = now - timedelta(days=7)
        one_month_ago = now - timedelta(days=30)

        user_movies = session.query(UserMovie).filter(UserMovie.user_id == user_id).all()

        watched = [um for um in user_movies if um.watched]
        total_watched = len(watched)

        watched_this_week = len([um for um in watched if um.date_watched and um.date_watched >= one_week_ago])
        watched_this_month = len([um for um in watched if um.date_watched and um.date_watched >= one_month_ago])

        ratings = [um.rating for um in watched if um.rating is not None]
        average_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0.0

        day_names = [um.date_watched.strftime('%A') for um in watched if um.date_watched]
        most_productive_day = Counter(day_names).most_common(1)[0][0] if day_names else 'No data'

        total_watchlist = len([um for um in user_movies if um.in_watchlist and not um.watched])
        rated_movies = len([um for um in watched if um.rating is not None])

        # Aggregate genres from persisted user_movies.genres (JSON array of names)
        import json as _json
        genre_counter = Counter()
        for um in watched:
            if um.genres:
                try:
                    names = _json.loads(um.genres)
                    if isinstance(names, list):
                        for n in names:
                            if isinstance(n, str) and n.strip():
                                genre_counter[n.strip()] += 1
                except Exception:
                    continue
        favorite_genres = [{"genre": g, "count": c} for g, c in genre_counter.most_common(5)]

        return UserStatsSchema(
            totalWatched=total_watched,
            watchedThisWeek=watched_this_week,
            watchedThisMonth=watched_this_month,
            averageRating=average_rating,
            favoriteGenres=favorite_genres,
            totalWatchlist=total_watchlist,
            mostProductiveDay=most_productive_day,
            ratedMovies=rated_movies,
        )


