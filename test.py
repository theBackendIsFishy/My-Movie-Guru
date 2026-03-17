import pickle
import pandas as pd
movies = pickle.load(open("movie_list.pkl", "rb"))
movies = pd.DataFrame(movies)
print(movies.head(5))