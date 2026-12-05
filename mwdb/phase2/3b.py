from __future__ import division
import pandas as pd
import sys
import numpy as np
import os

# The dataset is shared with phase1; resolve it from this file so the script works from any directory.
DATASET_ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase1', 'phase1_dataset')


def group_by_df(target, group_by):
    return pd.DataFrame({target: group_by}).reset_index()


# METHOD TO CALCULATE THE COACTOR MATRIX WHICH GIVES A DATAFRAME WITH RELATIONSHIP BETWEEN TWO ACTORS BASED ON
# NUMBER OF MOVIES THEY HAVE ACTED ON
def find_coactor_mat():
    df_movie_actor_actor = pd.merge(df_movie_actor, df_movie_actor, on='movieid')
    df_coactor = group_by_df('coact_count', df_movie_actor_actor.groupby(['actorid_x', 'actorid_y'])['movieid'].count())
    coactor_matrix = df_coactor.pivot(index='actorid_x', columns='actorid_y', values='coact_count')
    coactor_matrix.fillna(0, inplace=True)
    return coactor_matrix


# RWR ALGORITHM METHOD
def rwr():
    #pdb.set_trace()
    A = coactor_matrix.values
    V = v.values
    arr = A.sum(axis=0)
    matrix = coactor_matrix.div(arr)
    A = matrix.values
    c = 0.85
    U = V.copy()
    error = sys.maxsize

    while error > 0.001:
        old_U = U
        U = np.matmul((1-c)*A, U) + c*V
        diff = U - old_U
        error = sum(abs(diff))

    df = pd.Series(data=U, index=coactor_matrix.columns)
    df = df.drop(seed_set, axis=0)
    df = df.sort_values(axis=0, ascending=False)
    return df[0:10]


# METHOD TO COMPUTE THE V COLUMN VECTOR
def transform():
    df = pd.Series(data=np.zeros(len(coactor_matrix.index)), index=coactor_matrix.columns)

    for i in seed_set:
        df.at[i] = 1/float(len(seed_set))
    return df


if __name__ == '__main__':
    #import pdb
    #pdb.set_trace()
    seed_set = sys.argv[1]
    seed_set = [int(i) for i in seed_set.split(",")]
    df_movie_actor = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'movie-actor.csv'))[['movieid', 'actorid']]
    imdb_actor_info = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'imdb-actor-info.csv')).rename(columns={'actorid': 'id'})[['id','name']]
    if not set(seed_set) < set(imdb_actor_info['id'].unique()):
        exit()
    coactor_matrix = find_coactor_mat()
    v = transform()
    similar_actors = rwr()
    similar_actors = similar_actors.to_frame().reset_index()
    similar_actors = pd.merge(similar_actors, imdb_actor_info, 'inner', left_on='actorid_y', right_on='id')
    similar_actors = similar_actors.drop('id', axis = 1)
    print(similar_actors)


