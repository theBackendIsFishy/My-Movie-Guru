# movie_filter_model.py
import pandas as pd

def load_movies(csv_path):
    df = pd.read_csv(csv_path)

    # Standardize genre column (convert "Action, Drama" → ["Action","Drama"])
    def parse_genre(g):
        if isinstance(g, str):
            return [x.strip().lower() for x in g.split(",")]
        return []
    
    df["genres_list"] = df["genres"].apply(parse_genre)

    return df


def advanced_filter_movies(df, year=None, genres=None, min_rating=None):
    filtered = df.copy()

    # YEAR FILTER
    if year:
        try:
            filtered = filtered[filtered["year"] == int(year)]
        except:
            pass

    # GENRE FILTER
    if genres:
        genres = [g.strip().lower() for g in genres]
        filtered = filtered[filtered["genres_list"].apply(lambda x: all(g in x for g in genres))]

    # RATING FILTER
    if min_rating:
        try:
            filtered = filtered[filtered["vote"] >= float(min_rating)]
        except:
            pass

    return filtered.head(20)  # top 20 results
