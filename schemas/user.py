from typing import List, Optional
from pydantic import BaseModel


class UserSchema(BaseModel):
    id: int
    email: str


class UserListSchema(BaseModel):
    users: List[UserSchema]


class UserDeleteSchema(BaseModel):
    message: str


class UserCreateSchema(BaseModel):
    email: str
    password: str


class LoginSchema(BaseModel):
    email: str
    password: str


class MovieSearchQuery(BaseModel):
    query: str
    page: Optional[int] = 1


class MovieListItem(BaseModel):
    id: int  # TMDB id
    title: str
    poster_path: Optional[str] = None
    release_date: Optional[str] = None
    dateAdded: Optional[str] = None
    dateWatched: Optional[str] = None
    rating: Optional[int] = None
    userComment: Optional[str] = None


class WatchlistResponse(BaseModel):
    movies: List[MovieListItem]


class WatchedResponse(BaseModel):
    movies: List[MovieListItem]


class MovieStatusSchema(BaseModel):
    inWatchlist: bool
    watched: bool
    rating: Optional[int] = None
    notes: Optional[str] = None
    dateWatched: Optional[str] = None


class MessageSchema(BaseModel):
    message: str


class MovieNoteSchema(BaseModel):
    id: int
    userId: int
    movieTitle: str
    director: str
    genre: str
    rating: int
    notes: str
    watchDate: str
    dateAdded: str


class MovieNoteCreate(BaseModel):
    movieTitle: str
    director: str
    genre: str
    rating: int
    notes: str
    watchDate: str


class MovieNotesResponse(BaseModel):
    notes: List[MovieNoteSchema]


# Path parameter models for flask_openapi3 route handlers
class UserPath(BaseModel):
    user_id: int


class UserMoviePath(BaseModel):
    user_id: int
    movie_id: int


class NotePath(BaseModel):
    user_id: int
    note_id: int


class MoviePath(BaseModel):
    movie_id: int


