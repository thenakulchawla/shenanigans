import pandas as pd
import numpy as np
import os
from tensorly.decomposition import parafac
import tensorly as tl
from sklearn.cluster import KMeans

# The dataset is shared with phase1; resolve it from this file so the script works from any directory.
DATASET_ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase1', 'phase1_dataset')

def cp_movie_actor_year_tensor():
    print('Cp Decomposition of Movie year and actor tensor')
    df_actor = readcsv('movie-actor.csv')
    df_movies = readcsv('mlmovies.csv')
    df_movies['year'] = df_movies['moviename'].str.extract(r'\((\d{4})\)\s*$', expand=False).astype(int)
    movie_actor_year_df = pd.merge(df_movies[['movieid', 'year']],df_actor[['movieid', 'actorid']],on='movieid')
    movie_actor_year_df['count'] = 1
    actorid = list(sorted(set(movie_actor_year_df.actorid)))
    year = list(sorted(set(movie_actor_year_df.year)))
    movieid = list(sorted(set(movie_actor_year_df.movieid)))
    total_num_of_elements = len(actorid)*len(movieid)*len(year)
    tensor = np.zeros(total_num_of_elements).reshape(len(actorid), len(movieid),len(year))
    for index, row in movie_actor_year_df.iterrows():
        a_index = actorid.index(row['actorid'])
        m_index = movieid.index(row['movieid'])
        y_index = year.index(row['year'])
        tensor[a_index,m_index,y_index] = 1

    _tensor = tl.tensor(tensor)

    _, factor = parafac(_tensor, 5, n_iter_max=100, init='svd', tol=1e-06, random_state=None, verbose=False)
    actor_f = pd.DataFrame(data=tl.to_numpy(factor[0]))
    movie_f = pd.DataFrame(data=tl.to_numpy(factor[1]))
    year_f = pd.DataFrame(data=tl.to_numpy(factor[2]))
    print_latent_semantics(5,actor_f.T, "actor semantics")
    print_latent_semantics(5, movie_f.T, "movie semantics")
    print_latent_semantics(5, year_f.T, "year semantics")

    actor_groups = create_non_overlapping_groups(5,actor_f,actorid)
    actor_info = readcsv('imdb-actor-info.csv')
    actor_groups = pd.merge(actor_info,actor_groups,on='id')
    print(actor_groups.iloc[:,[1,3]].sort_values(['groups','name'], ascending=[True, True]).to_string())

    movie_groups = create_non_overlapping_groups(5,movie_f,movieid)
    movie_groups = pd.merge(df_movies, movie_groups,left_on='movieid', right_on='id')
    print(movie_groups[['moviename', 'groups']].sort_values('groups').to_string())
    # phase1's dataset spans only 4 years, fewer than the 5 groups used for actors and movies
    year_groups = create_non_overlapping_groups(min(5, len(year)),year_f,year)
    print(year_groups.sort_values('groups').to_string())

def print_latent_semantics(no_of_semantics,df, label):
    print(label)
    list = df.values.tolist()
    for i in range(0,no_of_semantics):
         print(list[i])
    print()

def readcsv(name):
    df = pd.read_csv(os.path.join(DATASET_ROOT_PATH, name))
    # phase1's actor file calls the id column 'actorid'; this script expects 'id'
    if name == 'imdb-actor-info.csv':
        df = df.rename(columns={'actorid': 'id'})
    return df

def create_non_overlapping_groups(no_groups,actor_similarity_reduced,labels):
    km = KMeans(copy_x=True, init='k-means++', max_iter=300,
                n_clusters=no_groups, n_init=10,
                random_state=None, tol=0.0001, verbose=0)

    km.fit(actor_similarity_reduced)
    df = pd.DataFrame({
        'id': labels,
        'groups': km.labels_.tolist()
    })
    return df

if __name__ == '__main__':
    cp_movie_actor_year_tensor()