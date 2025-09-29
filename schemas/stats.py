from typing import List, Dict, Any
from pydantic import BaseModel


class FavoriteGenreItem(BaseModel):
    genre: str
    count: int


class UserStatsSchema(BaseModel):
    totalWatched: int
    watchedThisWeek: int
    watchedThisMonth: int
    averageRating: float
    favoriteGenres: List[FavoriteGenreItem]
    totalWatchlist: int
    mostProductiveDay: str
    ratedMovies: int


class UserStatsResponse(BaseModel):
    userId: int
    stats: UserStatsSchema


