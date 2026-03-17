# movie_model.py

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity



class MovieRecommender:

    def __init__(self, df):
        """
        Initialize the recommender with a DataFrame that already contains
        'title', 'poster', 'genres', 'overview', 'vote' etc.
        """
        self.df = df.copy()

        # Fill NaN to avoid errors
        self.df["genres"] = self.df["genres"].fillna("")
        self.df["overview"] = self.df["overview"].fillna("")

        # Create a single metadata string for each movie
        self.df["metadata"] = (
            self.df["genres"].astype(str) + " " + self.df["overview"].astype(str)
        )

        # Vectorize metadata
        vectorizer = CountVectorizer(stop_words="english")
        self.matrix = vectorizer.fit_transform(self.df["metadata"])

        # Pre-calc similarity matrix
        self.similarity = cosine_similarity(self.matrix)

        # Reset index → easier lookup
        self.df = self.df.reset_index(drop=True)

    # ---------------------------------------------------------------------

    def recommend(self, title, top_n=10):
        """
        Recommend movies based on title similarity.
        Returns a list of dictionaries for the HTML page.
        """

        if title not in self.df["title"].values:
            return []

        index = self.df[self.df["title"] == title].index[0]

        # Get pair distances
        sims = list(enumerate(self.similarity[index]))

        # Sort by similarity score (skip the same movie itself)
        sims = sorted(sims, key=lambda x: x[1], reverse=True)[1 : top_n + 1]

        # Prepare output list
        data = []
        for i, score in sims:
            row = self.df.iloc[i]

            data.append({
                "title": row["title"],
                "poster": row.get("poster", ""),
                "genres": row.get("genres", ""),
                "vote": row.get("vote", ""),
                "overview": row.get("overview", "")
            })

        return data

    # ---------------------------------------------------------------------

    def popular(self, top_n=10):
        """
        Return popular / trending movies sorted by vote/rating.
        """

        df_sorted = self.df.sort_values(by="vote", ascending=False).head(top_n)
        return df_sorted.to_dict(orient="records")
