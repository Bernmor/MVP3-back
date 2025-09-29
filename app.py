from flask import request, redirect
from flask_openapi3 import Info, OpenAPI, Tag
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

import json
import logging
import os
from urllib import request as urlrequest
from urllib import error as urlerror
from urllib.parse import urlencode
import threading
import time

from schemas import (
    ErrorSchema,
    UserSchema,
    UserListSchema,
    UserDeleteSchema,
    UserCreateSchema,
    LoginSchema,
    MovieSearchQuery,
    UserStatsSchema,
    UserStatsResponse,
    WatchlistResponse,
    WatchedResponse,
    MovieListItem,
    MovieStatusSchema,
    MessageSchema,
    MovieNoteSchema,
    MovieNoteCreate,
    MovieNotesResponse,
    UserPath,
    UserMoviePath,
    NotePath,
    MoviePath,
)

from models.__init__ import Session
from models.users import User
from models.user_movies import UserMovie
from models.user_stats import UserStats
from models.movie_notes import MovieNote
from models.purchases import Purchase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

info = Info(title="Backend API for movie dashboard", version="1.0.0")
app = OpenAPI(__name__, info=info)
CORS(app)

home_tag = Tag(
    name="Documentation",
    description="Documentation selection: Swagger, Redoc or RapiDoc",
)
user_tag = Tag(name="User", description="Add, view and remove users to the base")
user_movie_tag = Tag(
    name="UserMovie", description="Add, view and remove user movies to the base"
)
purchase_tag = Tag(
    name="Purchase", description="Add, view and remove purchases to the base"
)
movie_tag = Tag(
    name="Movie", description="Proxy endpoints for The Movie Database (TMDB)"
)
stats_tag = Tag(name="Stats", description="Compute and retrieve user movie statistics")
auth_tag = Tag(name="Auth", description="Authentication endpoints")
notes_tag = Tag(name="Notes", description="Movie notes endpoints")


# In-memory cache for TMDB movie details (simple TTL + size cap)
TMDB_DETAILS_CACHE = {}  # movie_id -> {"data": dict, "expires_at": float}
TMDB_CACHE_LOCK = threading.Lock()
TMDB_CACHE_TTL_SECONDS = int(os.getenv("TMDB_CACHE_TTL_SECONDS", "14400"))  # 4 hours
TMDB_CACHE_MAX_SIZE = int(os.getenv("TMDB_CACHE_MAX_SIZE", "500"))


# Helper to fetch minimal movie data from TMDB for enrichment
def _fetch_tmdb_basic(movie_id: int) -> dict:
    """Return minimal TMDB fields for a movie_id or empty dict on error.

    Keys: title, poster_path, release_date
    """
    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        return {}
    base_url = f"https://api.themoviedb.org/3/movie/{movie_id}"
    query = urlencode({"api_key": api_key, "language": "en-US"})
    url = f"{base_url}?{query}"
    try:
        req = urlrequest.Request(url)
        with urlrequest.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
            genres = []
            raw_genres = data.get("genres")
            if isinstance(raw_genres, list):
                for g in raw_genres:
                    name = g.get("name") if isinstance(g, dict) else None
                    if name:
                        genres.append(name)
            return {
                "title": data.get("title") or data.get("name") or "",
                "poster_path": data.get("poster_path"),
                "release_date": data.get("release_date") or data.get("first_air_date"),
                "genres": genres,
            }
    except Exception:
        # Best-effort enrichment only
        return {}


@app.teardown_appcontext
def remove_scoped_session(exception=None):
    try:
        # Ensure scoped SQLAlchemy sessions are removed per request context
        Session.remove()
    except Exception:
        # Best-effort cleanup; avoid blocking teardown on cleanup errors
        pass


@app.get("/", tags=[home_tag])
def home():
    """Redireciona para /openapi, tela que permite a escolha do estilo de documentação."""
    return redirect("/openapi")


@app.post(
    "/api/v1/register",
    tags=[user_tag],
    responses={"201": UserSchema, "400": ErrorSchema, "409": ErrorSchema},
)
def register(body: UserCreateSchema):
    """Register a new user.

    Method: POST
    Consumes: application/json
    Body JSON:
      - email: string (required)
      - password: string (required)

    Responses:
      - 201: Created. Returns UserSchema
      - 400: Missing or invalid fields (ErrorSchema)
      - 409: Email already exists (ErrorSchema)
    """
    session = Session()
    try:
        data = body.model_dump()

        # Validate required fields
        if not data or "email" not in data or "password" not in data:
            return ErrorSchema(
                message="Email and password are required"
            ).model_dump(), 400

        email = data["email"].strip()
        password = data["password"]

        # Validate empty fields
        if not email or not password:
            return ErrorSchema(
                message="Email and password cannot be empty"
            ).model_dump(), 400

        # Check if user already exists
        existing_user = session.query(User).filter((User.email == email)).first()
        if existing_user:
            return ErrorSchema(message="Email already exists").model_dump(), 409

        try:
            hashed_password = generate_password_hash(password)
            new_user = User(email=email, password=hashed_password)
            session.add(new_user)
            session.commit()
            return UserSchema(id=new_user.id, email=new_user.email).model_dump(), 201
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            session.rollback()
            return ErrorSchema(message="Failed to create user").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.post(
    "/api/v1/user",
    tags=[user_tag],
    responses={"201": UserSchema, "400": ErrorSchema, "409": ErrorSchema},
)
def create_user(body: UserCreateSchema):
    """Create a user (alias of register).

    Method: POST
    Consumes: application/json
    Body JSON:
      - email: string (required)
      - password: string (required)

    Responses:
      - 201: Created. Returns UserSchema
      - 400: Missing or invalid fields (ErrorSchema)
      - 409: Email already exists (ErrorSchema)
    """
    session = Session()
    try:
        data = body.model_dump()
        if not data or "email" not in data or "password" not in data:
            return ErrorSchema(
                message="Email and password are required"
            ).model_dump(), 400
        hashed_password = generate_password_hash(data["password"])
        try:
            new_user = User(email=data["email"], password=hashed_password)
            session.add(new_user)
            session.commit()
            return UserSchema(id=new_user.id, email=new_user.email).model_dump(), 201
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            session.rollback()
            return ErrorSchema(message="Failed to create user").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get("/api/v1/user", tags=[user_tag], responses={"200": UserListSchema})
def get_users():
    """List all users.

    Method: GET
    Produces: application/json
    Body: none

    Responses:
      - 200: UserListSchema
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        users = session.query(User).all()
        return UserListSchema(
            users=[UserSchema(id=u.id, email=u.email) for u in users]
        ).model_dump()
    except Exception as e:
        logger.error(f"Error getting users: {e}")
        session.rollback()
        return ErrorSchema(message="Failed to get users").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get(
    "/api/v1/user/<int:user_id>",
    tags=[user_tag],
    responses={"200": UserSchema},
)
def get_user(path: UserPath):
    """Get a single user by id.

    Method: GET
    Path params:
      - user_id: integer (required)

    Responses:
      - 200: UserSchema
      - 404: Not found (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        return UserSchema(id=user.id, email=user.email).model_dump()
    except Exception as e:
        logger.error(f"Error getting user: {e}")
        session.rollback()
        return ErrorSchema(message="Failed to get user").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.delete(
    "/api/v1/user/<int:user_id>",
    tags=[user_tag],
    responses={"204": None},
)
def delete_user(path: UserPath):
    """Delete a user by id.

    Method: DELETE
    Path params:
      - user_id: integer (required)

    Responses:
      - 204: No Content on success
      - 404: Not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        # Remove or detach dependent records to satisfy FK constraints
        session.query(UserMovie).filter(UserMovie.user_id == path.user_id).delete(
            synchronize_session=False
        )
        session.query(MovieNote).filter(MovieNote.user_id == path.user_id).delete(
            synchronize_session=False
        )
        session.query(UserStats).filter(UserStats.user_id == path.user_id).delete(
            synchronize_session=False
        )
        # Purchases: keep record but detach from user
        session.query(Purchase).filter(Purchase.user_id == path.user_id).update(
            {Purchase.user_id: None}, synchronize_session=False
        )
        session.delete(user)
        session.commit()
        return UserDeleteSchema(message="User deleted successfully").model_dump(), 200
    except Exception:
        logger.exception("Failed to delete user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to delete user").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.post(
    "/api/v1/login",
    tags=[auth_tag],
    responses={"200": UserSchema, "400": ErrorSchema, "401": ErrorSchema},
)
def login(body: LoginSchema):
    """Authenticate a user and return basic user info.

    Method: POST
    Consumes: application/json
    Body JSON:
      - email: string (required)
      - password: string (required)

    Responses:
      - 200: UserSchema (on valid credentials)
      - 400: Missing email/password (ErrorSchema)
      - 401: Invalid credentials (ErrorSchema)
    """
    session = Session()
    try:
        data = body.model_dump()
        email = (data.get("email") or "").strip()
        password = data.get("password") or ""
        if not email or not password:
            return ErrorSchema(
                message="Email and password are required"
            ).model_dump(), 400

        user = session.query(User).filter(User.email == email).one_or_none()
        if not user or not check_password_hash(user.password, password):
            return ErrorSchema(message="Invalid credentials").model_dump(), 401
        return UserSchema(id=user.id, email=user.email).model_dump()
    except Exception:
        logger.exception("Login failed for %s", email)
        return ErrorSchema(message="Login failed").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get("/api/v1/movies/<int:movie_id>", tags=[movie_tag])
def get_movie_details(path: MoviePath):
    """Fetch movie details from TMDB and return them.

    Method: GET
    Path params:
      - movie_id: integer (required)

    Notes:
      - Requires env var TMDB_API_KEY (TMDB v3 API key)
      - Responses are cached in-memory for a short TTL to speed up repeat views
      - Upstream TMDB timeout is 5 seconds

    Responses:
      - 200: TMDB movie payload (pass-through)
      - 404: Movie not found (ErrorSchema)
      - 502: Upstream failure (ErrorSchema)
    """
    # Try cache first for fast responses on repeated views
    now_epoch = time.time()
    try:
        with TMDB_CACHE_LOCK:
            cached = TMDB_DETAILS_CACHE.get(path.movie_id)
            if (
                cached
                and cached.get("expires_at", 0) > now_epoch
                and cached.get("data") is not None
            ):
                return cached["data"]
    except Exception:
        # Cache is best-effort; continue on any cache error
        pass

    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        return ErrorSchema(message="TMDB_API_KEY not configured").model_dump(), 500

    base_url = f"https://api.themoviedb.org/3/movie/{path.movie_id}"
    query = urlencode({"api_key": api_key, "language": "en-US"})
    url = f"{base_url}?{query}"

    try:
        req = urlrequest.Request(url)
        with urlrequest.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
            # Store successful response in cache
            try:
                with TMDB_CACHE_LOCK:
                    # Evict one oldest item if cache is at capacity
                    if len(TMDB_DETAILS_CACHE) >= TMDB_CACHE_MAX_SIZE:
                        try:
                            oldest_key = min(
                                TMDB_DETAILS_CACHE.items(),
                                key=lambda kv: kv[1].get("expires_at", 0),
                            )[0]
                            TMDB_DETAILS_CACHE.pop(oldest_key, None)
                        except Exception:
                            TMDB_DETAILS_CACHE.clear()
                    TMDB_DETAILS_CACHE[path.movie_id] = {
                        "data": data,
                        "expires_at": now_epoch + TMDB_CACHE_TTL_SECONDS,
                    }
            except Exception:
                # Ignore cache write failures
                pass
            # pass through TMDB payload
            return data
    except urlerror.HTTPError as e:
        if e.code == 404:
            return ErrorSchema(message="Movie not found").model_dump(), 404
        logger.exception("TMDB HTTP error while fetching movie %s", path.movie_id)
        return ErrorSchema(message="Failed to fetch movie details").model_dump(), 502
    except Exception:
        logger.exception("Unexpected error while fetching movie %s", path.movie_id)
        return ErrorSchema(message="Failed to fetch movie details").model_dump(), 502


@app.get("/api/v1/movies/search", tags=[movie_tag])
def search_movies(query: MovieSearchQuery):
    """Search movies via TMDB and return results.

    Method: GET
    Query params:
      - query: string (required) — search text
      - page: integer (optional, default 1)

    Notes:
      - Requires env var TMDB_API_KEY (TMDB v3 API key)

    Responses:
      - 200: TMDB search result payload
      - 400: Missing query (ErrorSchema)
      - 502: Upstream failure (ErrorSchema)
    """
    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        return ErrorSchema(message="TMDB_API_KEY not configured").model_dump(), 500

    query_param = (query.query or "").strip()
    page = str(query.page or 1)
    if not query_param:
        return ErrorSchema(
            message="Missing required query parameter: query"
        ).model_dump(), 400

    base_url = "https://api.themoviedb.org/3/search/movie"
    query = urlencode(
        {
            "api_key": api_key,
            "language": "en-US",
            "query": query_param,
            "page": page,
            "include_adult": "false",
        }
    )
    url = f"{base_url}?{query}"

    try:
        req = urlrequest.Request(url)
        with urlrequest.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
            return data
    except urlerror.HTTPError as e:
        if e.code == 404:
            return ErrorSchema(message="No results found").model_dump(), 404
        logger.exception("TMDB HTTP error during search: %s", e)
        return ErrorSchema(message="Failed to search movies").model_dump(), 502
    except Exception:
        logger.exception("Unexpected error during movie search")
        return ErrorSchema(message="Failed to search movies").model_dump(), 502


@app.get(
    "/api/v1/users/<int:user_id>/watchlist",
    tags=[user_movie_tag],
    responses={"200": WatchlistResponse, "404": ErrorSchema},
)
def get_watchlist(path: UserPath):
    """Get the user's current watchlist.

    Method: GET
    Path params:
      - user_id: integer (required)

    Responses:
      - 200: WatchlistResponse
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        items = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id,
                UserMovie.in_watchlist.is_(True),
                UserMovie.watched.is_(False),
            )
            .all()
        )
        movies = []
        updated_any = False
        for um in items:
            # Prefer persisted fields; if missing, best-effort enrichment
            title = getattr(um, "title", None)
            poster_path = getattr(um, "poster_path", None)
            release_date = getattr(um, "release_date", None)
            orig_title, orig_poster, orig_release = title, poster_path, release_date
            if not title or not poster_path or not release_date:
                enriched = _fetch_tmdb_basic(um.movie_id)
                if enriched:
                    title = title or enriched.get("title")
                    poster_path = poster_path or enriched.get("poster_path")
                    release_date = release_date or enriched.get("release_date")
                    # Persist backfill if we improved any field
                    if (
                        (not orig_title and title)
                        or (not orig_poster and poster_path)
                        or (not orig_release and release_date)
                    ):
                        um.title = title or um.title
                        um.poster_path = poster_path or um.poster_path
                        um.release_date = release_date or um.release_date
                        updated_any = True
            movies.append(
                MovieListItem(
                    id=um.movie_id,
                    title=title or "",
                    poster_path=poster_path,
                    release_date=release_date,
                    dateAdded=um.date_added.isoformat() if um.date_added else None,
                ).model_dump()
            )
        if updated_any:
            try:
                session.commit()
            except Exception:
                session.rollback()
        return WatchlistResponse(movies=movies).model_dump()
    except Exception:
        logger.exception("Failed to get watchlist for user %s", path.user_id)
        return ErrorSchema(message="Failed to get watchlist").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get(
    "/api/v1/users/<int:user_id>/watched",
    tags=[user_movie_tag],
    responses={"200": WatchedResponse, "404": ErrorSchema},
)
def get_watched(path: UserPath):
    """Get the user's watched movies.

    Method: GET
    Path params:
      - user_id: integer (required)

    Responses:
      - 200: WatchedResponse
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        items = (
            session.query(UserMovie)
            .filter(UserMovie.user_id == path.user_id, UserMovie.watched.is_(True))
            .all()
        )
        movies = []
        updated_any = False
        for um in items:
            title = getattr(um, "title", None)
            poster_path = getattr(um, "poster_path", None)
            release_date = getattr(um, "release_date", None)
            orig_title, orig_poster, orig_release = title, poster_path, release_date
            if not title or not poster_path or not release_date:
                enriched = _fetch_tmdb_basic(um.movie_id)
                if enriched:
                    title = title or enriched.get("title")
                    poster_path = poster_path or enriched.get("poster_path")
                    release_date = release_date or enriched.get("release_date")
                    if (
                        (not orig_title and title)
                        or (not orig_poster and poster_path)
                        or (not orig_release and release_date)
                    ):
                        um.title = title or um.title
                        um.poster_path = poster_path or um.poster_path
                        um.release_date = release_date or um.release_date
                        updated_any = True
            movies.append(
                MovieListItem(
                    id=um.movie_id,
                    title=title or "",
                    poster_path=poster_path,
                    release_date=release_date,
                    dateWatched=um.date_watched.isoformat()
                    if um.date_watched
                    else None,
                    rating=um.rating,
                    userComment=um.notes,
                ).model_dump()
            )
        # Sort by dateWatched desc and take top 5 in the frontend if needed
        if updated_any:
            try:
                session.commit()
            except Exception:
                session.rollback()
        return WatchedResponse(movies=movies).model_dump()
    except Exception:
        logger.exception("Failed to get watched for user %s", path.user_id)
        return ErrorSchema(message="Failed to get watched").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/status",
    tags=[user_movie_tag],
    responses={"200": MovieStatusSchema, "404": ErrorSchema},
)
def get_movie_status(path: UserMoviePath):
    """Get a user's status for a specific movie.

    Method: GET
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)

    Responses:
      - 200: MovieStatusSchema
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        if not um:
            return MovieStatusSchema(inWatchlist=False, watched=False).model_dump()
        return MovieStatusSchema(
            inWatchlist=bool(um.in_watchlist and not um.watched),
            watched=bool(um.watched),
            rating=um.rating,
            notes=um.notes,
            dateWatched=um.date_watched.isoformat() if um.date_watched else None,
        ).model_dump()
    except Exception:
        logger.exception("Failed to get movie status for user %s", path.user_id)
        return ErrorSchema(message="Failed to get movie status").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.post(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/watchlist",
    tags=[user_movie_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def add_to_watchlist(path: UserMoviePath):
    """Add a movie to the user's watchlist.

    Method: POST
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)

    Responses:
      - 200: MessageSchema("Added to watchlist")
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        # Try to fetch TMDB metadata for persistence (best-effort)
        meta = _fetch_tmdb_basic(path.movie_id)
        if not um:
            um = UserMovie(
                user_id=path.user_id,
                movie_id=path.movie_id,
                in_watchlist=True,
                watched=False,
                title=meta.get("title") if meta else None,
                poster_path=meta.get("poster_path") if meta else None,
                release_date=meta.get("release_date") if meta else None,
                genres=(
                    json.dumps(meta.get("genres"))
                    if meta and meta.get("genres")
                    else None
                ),
            )
            session.add(um)
        else:
            um.in_watchlist = True
            um.watched = False
            if meta:
                um.title = meta.get("title") or um.title
                um.poster_path = meta.get("poster_path") or um.poster_path
                um.release_date = meta.get("release_date") or um.release_date
                try:
                    if meta.get("genres"):
                        um.genres = json.dumps(meta.get("genres"))
                except Exception:
                    pass
        session.commit()
        return MessageSchema(message="Added to watchlist").model_dump()
    except Exception:
        logger.exception("Failed to add to watchlist for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to add to watchlist").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.post(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/watched",
    tags=[user_movie_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def mark_watched(path: UserMoviePath):
    """Mark a movie as watched for the user.

    Method: POST
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)

    Responses:
      - 200: MessageSchema("Marked as watched")
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        meta = _fetch_tmdb_basic(path.movie_id)
        if not um:
            um = UserMovie(
                user_id=path.user_id,
                movie_id=path.movie_id,
                in_watchlist=False,
                watched=True,
                title=meta.get("title") if meta else None,
                poster_path=meta.get("poster_path") if meta else None,
                release_date=meta.get("release_date") if meta else None,
                genres=(
                    json.dumps(meta.get("genres"))
                    if meta and meta.get("genres")
                    else None
                ),
            )
            session.add(um)
        else:
            um.watched = True
            um.in_watchlist = False
            if meta:
                um.title = meta.get("title") or um.title
                um.poster_path = meta.get("poster_path") or um.poster_path
                um.release_date = meta.get("release_date") or um.release_date
                try:
                    if meta.get("genres"):
                        um.genres = json.dumps(meta.get("genres"))
                except Exception:
                    pass
        from datetime import datetime

        um.date_watched = datetime.now()
        session.commit()
        return MessageSchema(message="Marked as watched").model_dump()
    except Exception:
        logger.exception("Failed to mark watched for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to mark watched").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.delete(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/watchlist",
    tags=[user_movie_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def remove_from_watchlist(path: UserMoviePath):
    """Remove a movie from the user's watchlist.

    Method: DELETE
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)

    Responses:
      - 200: MessageSchema("Removed from watchlist")
      - 404: Not in watchlist or user not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        if not um or not um.in_watchlist:
            return ErrorSchema(message="Not in watchlist").model_dump(), 404

        if not um.watched:
            # Not watched and in watchlist -> delete row entirely
            session.delete(um)
        else:
            # Still watched; keep row but remove from watchlist
            um.in_watchlist = False
        session.commit()
        return MessageSchema(message="Removed from watchlist").model_dump()
    except Exception:
        logger.exception("Failed to remove from watchlist for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to remove from watchlist").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.put(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/rating",
    tags=[user_movie_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def update_rating(path: UserMoviePath):
    """Update rating and notes for a watched movie.

    Method: PUT
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)
    Consumes: application/json
    Body JSON (partial allowed):
      - rating: number (optional)
      - notes: string (optional)

    Responses:
      - 200: MessageSchema("Rating updated")
      - 404: Movie not marked as watched or user not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        if not um or not um.watched:
            return ErrorSchema(message="Movie not marked as watched").model_dump(), 404
        data = request.get_json() or {}
        um.rating = data.get("rating")
        um.notes = data.get("notes")
        session.commit()
        return MessageSchema(message="Rating updated").model_dump()
    except Exception:
        logger.exception("Failed to update rating for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to update rating").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.delete(
    "/api/v1/users/<int:user_id>/movies/<int:movie_id>/watched",
    tags=[user_movie_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def unmark_watched(path: UserMoviePath):
    """Unmark a watched movie for the user.

    Method: DELETE
    Path params:
      - user_id: integer (required)
      - movie_id: integer (required)

    Responses:
      - 200: MessageSchema("Removed from watched")
      - 404: Not currently marked as watched (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        um = (
            session.query(UserMovie)
            .filter(
                UserMovie.user_id == path.user_id, UserMovie.movie_id == path.movie_id
            )
            .one_or_none()
        )
        if not um or not um.watched:
            return ErrorSchema(
                message="Not currently marked as watched"
            ).model_dump(), 404

        # If it's only watched (not in watchlist), remove the association. Otherwise, just unmark watched.
        if not um.in_watchlist:
            session.delete(um)
        else:
            um.watched = False
            um.date_watched = None
            um.rating = None
            um.notes = None

        session.commit()
        return MessageSchema(message="Removed from watched").model_dump()
    except Exception:
        logger.exception("Failed to unmark watched for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to unmark watched").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get(
    "/api/v1/users/<int:user_id>/notes",
    tags=[notes_tag],
    responses={"200": MovieNotesResponse, "404": ErrorSchema},
)
def list_notes(path: UserPath):
    """List all notes for a user.

    Method: GET
    Path params:
      - user_id: integer (required)

    Responses:
      - 200: MovieNotesResponse
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        items = session.query(MovieNote).filter(MovieNote.user_id == path.user_id).all()
        notes = [
            MovieNoteSchema(
                id=n.id,
                userId=n.user_id,
                movieTitle=n.movie_title,
                director=n.director,
                genre=n.genre,
                rating=n.rating,
                notes=n.notes,
                watchDate=n.watch_date.isoformat(),
                dateAdded=n.date_added.isoformat(),
            ).model_dump()
            for n in items
        ]
        return MovieNotesResponse(notes=notes).model_dump()
    except Exception:
        logger.exception("Failed to list notes for user %s", path.user_id)
        return ErrorSchema(message="Failed to list notes").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.post(
    "/api/v1/users/<int:user_id>/notes",
    tags=[notes_tag],
    responses={"201": MovieNoteSchema, "400": ErrorSchema, "404": ErrorSchema},
)
def create_note(path: UserPath):
    """Create a new note for a user.

    Method: POST
    Path params:
      - user_id: integer (required)
    Consumes: application/json (MovieNoteCreate)

    Responses:
      - 201: MovieNoteSchema
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404
        payload = request.get_json() or {}
        data = MovieNoteCreate(**payload)
        from datetime import datetime

        note = MovieNote(
            user_id=path.user_id,
            movie_title=data.movieTitle,
            director=data.director,
            genre=data.genre,
            rating=data.rating,
            notes=data.notes,
            watch_date=datetime.fromisoformat(data.watchDate).date(),
        )
        session.add(note)
        session.commit()
        return MovieNoteSchema(
            id=note.id,
            userId=note.user_id,
            movieTitle=note.movie_title,
            director=note.director,
            genre=note.genre,
            rating=note.rating,
            notes=note.notes,
            watchDate=note.watch_date.isoformat(),
            dateAdded=note.date_added.isoformat(),
        ).model_dump(), 201
    except Exception:
        logger.exception("Failed to create note for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to create note").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.put(
    "/api/v1/users/<int:user_id>/notes/<int:note_id>",
    tags=[notes_tag],
    responses={"200": MovieNoteSchema, "404": ErrorSchema},
)
def update_note(path: NotePath):
    """Update an existing note.

    Method: PUT
    Path params:
      - user_id: integer (required)
      - note_id: integer (required)
    Consumes: application/json (partial update supported)

    Responses:
      - 200: MovieNoteSchema
      - 404: Note not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        note = (
            session.query(MovieNote)
            .filter(MovieNote.user_id == path.user_id, MovieNote.id == path.note_id)
            .one_or_none()
        )
        if not note:
            return ErrorSchema(message="Note not found").model_dump(), 404
        payload = request.get_json() or {}
        # Partial update supported
        if "movieTitle" in payload:
            note.movie_title = payload["movieTitle"]
        if "director" in payload:
            note.director = payload["director"]
        if "genre" in payload:
            note.genre = payload["genre"]
        if "rating" in payload:
            note.rating = payload["rating"]
        if "notes" in payload:
            note.notes = payload["notes"]
        if "watchDate" in payload:
            from datetime import datetime

            note.watch_date = datetime.fromisoformat(payload["watchDate"]).date()
        session.commit()
        return MovieNoteSchema(
            id=note.id,
            userId=note.user_id,
            movieTitle=note.movie_title,
            director=note.director,
            genre=note.genre,
            rating=note.rating,
            notes=note.notes,
            watchDate=note.watch_date.isoformat(),
            dateAdded=note.date_added.isoformat(),
        ).model_dump()
    except Exception:
        logger.exception(
            "Failed to update note %s for user %s", path.note_id, path.user_id
        )
        session.rollback()
        return ErrorSchema(message="Failed to update note").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.delete(
    "/api/v1/users/<int:user_id>/notes/<int:note_id>",
    tags=[notes_tag],
    responses={"200": MessageSchema, "404": ErrorSchema},
)
def delete_note(path: NotePath):
    """Delete a note.

    Method: DELETE
    Path params:
      - user_id: integer (required)
      - note_id: integer (required)

    Responses:
      - 200: MessageSchema("Note deleted")
      - 404: Note not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        note = (
            session.query(MovieNote)
            .filter(MovieNote.user_id == path.user_id, MovieNote.id == path.note_id)
            .one_or_none()
        )
        if not note:
            return ErrorSchema(message="Note not found").model_dump(), 404
        session.delete(note)
        session.commit()
        return MessageSchema(message="Note deleted").model_dump()
    except Exception:
        logger.exception(
            "Failed to delete note %s for user %s", path.note_id, path.user_id
        )
        session.rollback()
        return ErrorSchema(message="Failed to delete note").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.put(
    "/api/v1/users/<int:user_id>/stats",
    tags=[stats_tag],
    responses={"200": UserStatsResponse, "404": ErrorSchema},
)
def upsert_user_stats(path: UserPath):
    """Compute and persist user statistics.

    Method: PUT
    Path params:
      - user_id: integer (required)

    Responses:
      - 200: UserStatsResponse (recomputed and saved)
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404

        stats = UserStats.compute_for_user(session, path.user_id)

        # persist
        record = (
            session.query(UserStats)
            .filter(UserStats.user_id == path.user_id)
            .one_or_none()
        )
        import json as _json

        if not record:
            record = UserStats(
                user_id=path.user_id,
                total_watched=stats.totalWatched,
                watched_this_week=stats.watchedThisWeek,
                watched_this_month=stats.watchedThisMonth,
                average_rating=stats.averageRating,
                favorite_genres=_json.dumps(
                    [g.model_dump() for g in stats.favoriteGenres]
                ),
                total_watchlist=stats.totalWatchlist,
                most_productive_day=stats.mostProductiveDay,
                rated_movies=stats.ratedMovies,
            )
            session.add(record)
        else:
            record.total_watched = stats.totalWatched
            record.watched_this_week = stats.watchedThisWeek
            record.watched_this_month = stats.watchedThisMonth
            record.average_rating = stats.averageRating
            record.favorite_genres = _json.dumps(
                [g.model_dump() for g in stats.favoriteGenres]
            )
            record.total_watchlist = stats.totalWatchlist
            record.most_productive_day = stats.mostProductiveDay
            record.rated_movies = stats.ratedMovies

        session.commit()

        return UserStatsResponse(userId=path.user_id, stats=stats).model_dump()
    except Exception:
        logger.exception("Failed to compute stats for user %s", path.user_id)
        session.rollback()
        return ErrorSchema(message="Failed to compute stats").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


@app.get(
    "/api/v1/users/<int:user_id>/stats",
    tags=[stats_tag],
    responses={"200": UserStatsResponse, "404": ErrorSchema},
)
def get_user_stats(path: UserPath):
    """Get user statistics.

    Method: GET
    Path params:
      - user_id: integer (required)

    Notes:
      - If no stats exist yet, they will be computed and returned.

    Responses:
      - 200: UserStatsResponse
      - 404: User not found (ErrorSchema)
      - 500: Server error (ErrorSchema)
    """
    session = Session()
    try:
        user = session.get(User, path.user_id)
        if not user:
            return ErrorSchema(message="User not found").model_dump(), 404

        record = (
            session.query(UserStats)
            .filter(UserStats.user_id == path.user_id)
            .one_or_none()
        )
        if not record:
            # compute on demand if not present
            return upsert_user_stats(path)

        import json as _json

        favorite_genres = (
            _json.loads(record.favorite_genres) if record.favorite_genres else []
        )
        stats = UserStatsSchema(
            totalWatched=record.total_watched,
            watchedThisWeek=record.watched_this_week,
            watchedThisMonth=record.watched_this_month,
            averageRating=record.average_rating,
            favoriteGenres=favorite_genres,
            totalWatchlist=record.total_watchlist,
            mostProductiveDay=record.most_productive_day,
            ratedMovies=record.rated_movies,
        )
        return UserStatsResponse(userId=path.user_id, stats=stats).model_dump()
    except Exception:
        logger.exception("Failed to get stats for user %s", path.user_id)
        return ErrorSchema(message="Failed to get stats").model_dump(), 500
    finally:
        try:
            session.close()
        except Exception:
            pass


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
