# app.py
from flask import Flask, render_template, request, redirect, url_for, flash
import pickle
import requests
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = "supersecretkey"  # change in production!

# -----------------------
# Configuration
# -----------------------
TMDB_API_KEY = "8265bd1679663a7ea12ac168da84d2e8"  # <-- replace with your TMDB API key
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

# -----------------------
# Load persisted data
# -----------------------
# movie_list.pkl expected to be a pandas DataFrame with at least: title, movie_id, (optionally) genres, release_year, vote_average
# similarity.pkl expected to be a square matrix / list of lists where index corresponds to DataFrame index
try:
    movies = pickle.load(open("movie_list.pkl", "rb"))
    if not isinstance(movies, pd.DataFrame):
        # try converting if stored as list/dict
        movies = pd.DataFrame(movies)
except Exception as e:
    print("Error loading movie_list.pkl:", e)
    movies = pd.DataFrame(columns=["title", "movie_id"])

try:
    similarity = pickle.load(open("similarity.pkl", "rb"))
except Exception as e:
    print("Warning: similarity.pkl couldn't be loaded or is missing. Movie-to-movie recommendations will not work.")
    similarity = None

# Helper to safely get numeric release year if available in dataset
def safe_year(val):
    try:
        return int(val)
    except:
        return None

# -----------------------
# TMDB helpers
# -----------------------
def fetch_poster(movie_id):
    """Fetch poster path and extra metadata from TMDB by movie id."""
    if not TMDB_API_KEY or not movie_id:
        return "", None, "", None, None, False
    try:
        url = f"https://api.themoviedb.org/3/movie/{movie_id}"
        params = {"api_key": TMDB_API_KEY, "language": "en-US"}
        r = requests.get(url, params=params, timeout=5)
        data = r.json()
        poster_path = data.get("poster_path")
        full_path = f"{TMDB_IMAGE_BASE}/{poster_path}" if poster_path else ""
        vote_average = data.get("vote_average")
        overview = data.get("overview")
        runtime = data.get("runtime")
        genres = data.get("genres")
        adult = data.get("adult", False)
        return full_path, vote_average, overview, runtime, genres, adult
    except Exception as e:
        # graceful fallback
        return "", None, "", None, None, False

def fetch_popular_movies(page=1):
    """Fetch popular movies from TMDB (used on home page)."""
    if not TMDB_API_KEY:
        return []
    try:
        url = "https://api.themoviedb.org/3/movie/popular"
        params = {"api_key": TMDB_API_KEY, "language": "en-US", "page": page}
        r = requests.get(url, params=params, timeout=5)
        data = r.json()
        results = data.get("results", [])[:12]
        popular = []
        for it in results:
            popular.append({
                "title": it.get("title"),
                "poster": f"{TMDB_IMAGE_BASE}/{it.get('poster_path')}" if it.get("poster_path") else "",
                "id": it.get("id"),
                "vote": it.get("vote_average"),
                "release_date": it.get("release_date")
            })
        return popular
    except Exception as e:
        return []

# -----------------------
# Recommendation Model 1: by selected movie (existing model)
# -----------------------
def recommend_by_movie(movie_title, top_n=10):
    """
    Uses similarity matrix to recommend movies related to movie_title.
    Returns list of dicts with movie metadata.
    """
    if similarity is None:
        return []

    if movie_title not in movies['title'].values:
        return []

    try:
        index = int(movies[movies['title'] == movie_title].index[0])
    except Exception:
        return []

    distances = list(enumerate(similarity[index]))
    distances = sorted(distances, key=lambda x: x[1], reverse=True)
    recommendations = []
    count = 0
    for idx, score in distances:
        if idx == index:
            continue
        if count >= top_n:
            break
        row = movies.iloc[idx]
        movie_id = row.get("movie_id")
        poster, vote, overview, runtime, genres, adult = fetch_poster(movie_id)
        recommendations.append({
            "title": row.get("title"),
            "poster": poster,
            "vote": vote if vote else row.get("vote_average"),
            "overview": overview,
            "runtime": runtime,
            "genres": ", ".join([g['name'] for g in (genres or [])]) if genres else row.get("genres", ""),
            "adult": adult,
            "tmdb_id": movie_id
        })
        count += 1
    return recommendations

# -----------------------
# Recommendation Model 2: by filters (stub / simple filter fallback)
# -----------------------
def recommend_by_filters(year=None, genres=None, min_rating=None, top_n=10):
    """
    This function is a placeholder for your second model. Right now it performs dataframe filtering:
    - year: exact year or None
    - genres: list of genre names (strings)
    - min_rating: numeric threshold
    It returns matching rows (best-effort).
    Once you train/plug in a proper model, replace the internals while keeping the API consistent.
    """
    df = movies.copy()
    # Ensure columns exist
    if df.empty:
        return []

    # Normalize possible columns
    if "release_year" in df.columns:
        df["year"] = pd.to_numeric(df["release_year"], errors="coerce")
    elif "release_date" in df.columns:
        df["year"] = pd.to_datetime(df["release_date"], errors="coerce").dt.year
    else:
        df["year"] = pd.NA

    if "vote_average" not in df.columns and "rating" in df.columns:
        df["vote_average"] = df["rating"]

    # Filter year
    if year:
        try:
            year = int(year)
            df = df[df["year"] == year]
        except:
            pass

    # Filter rating
    if min_rating:
        try:
            mr = float(min_rating)
            if "vote_average" in df.columns:
                df = df[pd.to_numeric(df["vote_average"], errors="coerce") >= mr]
        except:
            pass

    # Filter genres (assuming df['genres'] might be list-like or string containing names)
    if genres:
        genres = [g.strip().lower() for g in genres if g and g.strip()]
        if not df.empty:
            def has_genres(cell):
                if pd.isna(cell):
                    return False
                # if cell is list of dicts (from TMDB) or list of strings
                if isinstance(cell, (list, tuple)):
                    for it in cell:
                        if isinstance(it, dict) and "name" in it:
                            if it["name"].lower() in genres:
                                return True
                        elif isinstance(it, str):
                            if it.lower() in genres:
                                return True
                    return False
                # if cell is CSV string
                text = str(cell).lower()
                return any(g in text for g in genres)
            df = df[df["genres"].apply(has_genres)]

    # Sort by rating if available
    if "vote_average" in df.columns:
        df = df.sort_values(by="vote_average", ascending=False)

    # Limit top_n
    df = df.head(top_n)

    # Build results with TMDB extra metadata
    results = []
    for _, row in df.iterrows():
        movie_id = row.get("movie_id")
        poster, vote, overview, runtime, genres_tmdb, adult = fetch_poster(movie_id)
        results.append({
            "title": row.get("title"),
            "poster": poster,
            "vote": vote if vote else row.get("vote_average"),
            "overview": overview,
            "runtime": runtime,
            "genres": ", ".join([g['name'] for g in (genres_tmdb or [])]) if genres_tmdb else row.get("genres", ""),
            "adult": adult,
            "tmdb_id": movie_id
        })

    return results

# -----------------------
# Flask routes
# -----------------------
@app.route("/", methods=["GET", "POST"])
def index():
    movie_list = movies['title'].values if not movies.empty else []
    popular = fetch_popular_movies(page=1)  # show trending / popular on home
    if request.method == "POST":
        # two different forms: simple search form and filter form
        if request.form.get("action") == "search_movie":
            selected = request.form.get("movie_name")
            if not selected:
                flash("Please select a movie", "warning")
                return redirect(url_for("index"))
            return redirect(url_for("recommendations", by="movie", q=selected))
        elif request.form.get("action") == "filter_search":
            # collect filters
            year = request.form.get("year") or None
            genres = request.form.getlist("genres") or None
            min_rating = request.form.get("min_rating") or None
            # we'll redirect to recommendations page with query parameters
            # pass genres as comma-separated string
            genres_str = ",".join(genres) if genres else ""
            return redirect(url_for("recommendations", by="filters", year=year, genres=genres_str, rating=min_rating))
    return render_template("index.html", movie_list=movie_list, popular=popular)

@app.route("/recommendations")
def recommendations():
    """
    Query params:
      by=movie&q=movie_title
      by=filters&year=YYYY&genres=G1,G2&rating=7.5
    """
    by = request.args.get("by", "movie")
    results = []
    context = {}
    if by == "movie":
        q = request.args.get("q", "")
        context["mode"] = "movie"
        context["query"] = q
        results = recommend_by_movie(q, top_n=10)
        if not results:
            flash("No recommendations available for the selected movie.", "info")
    elif by == "filters":
        year = request.args.get("year") or None
        genres = request.args.get("genres") or ""
        genres_list = [g for g in genres.split(",") if g.strip()] if genres else []
        rating = request.args.get("rating") or None
        context["mode"] = "filters"
        context["query"] = {"year": year, "genres": genres_list, "rating": rating}
        results = recommend_by_filters(year=year, genres=genres_list, min_rating=rating, top_n=10)
        if not results:
            flash("No results from filter search. This feature is a placeholder and will be improved when the second model is integrated.", "info")
    else:
        flash("Unknown recommendation mode.", "danger")
    # Also show popular on recommendations page for continuity
    popular = fetch_popular_movies(page=1)
    return render_template("recommendations.html", recommendations=results, context=context, popular=popular)

@app.route("/about")
def about():
    return render_template("about.html")

# Simple health route
@app.route("/ping")
def ping():
    return "pong"

if __name__ == "__main__":
    # auto-detect host/port in development
    
    app.run(debug=True)
