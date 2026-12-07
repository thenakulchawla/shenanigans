#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import pandas as pd
import sys
import math
import numpy as np
import tensorly as tl
import task2d
import task1a

from sklearn.cluster import AgglomerativeClustering
from tensorly.decomposition import parafac

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')
MLTAGS_CSV = os.path.join(DATASET_DIR, 'mltags.csv')
MLMOVIES_CSV = os.path.join(DATASET_DIR, 'mlmovies.csv')
MLRATINGS_CSV = os.path.join(DATASET_DIR, 'mlratings.csv')
GENOME_TAGS_CSV = os.path.join(DATASET_DIR, 'genome-tags.csv')

def _group_by_df(target, group_by):
    return pd.DataFrame({target: group_by}).reset_index()

def task1c(df_mlratings, df_mlmovies, userid, R=5, debug=False):
    df_all_user_movies = df_mlratings.query('userid == {}'.format(userid))
    if debug:
        movies = pd.merge(df_mlmovies, df_all_user_movies, on='movieid')
        print(movies[['moviename', 'rating']].sort_values(['rating'], ascending=[False]).to_string(index=False))
    df_user_movies = df_all_user_movies.query('rating > 3'.format(userid))[['movieid']]
    df_other_users = pd.DataFrame({'userid': pd.merge(df_mlratings, df_user_movies, on='movieid', how='inner').query('rating > 3')['userid'].unique()[:100]})
    df_rel_user_ratings = pd.merge(df_mlratings, df_other_users, on='userid', how='inner').query('rating > 3')
    df_movies_of_interest = _group_by_df('count', df_rel_user_ratings.groupby(['movieid'])['rating'].count()).query('count > 10')[['movieid']]
    df_rel_user_ratings = pd.merge(df_rel_user_ratings, df_movies_of_interest, on='movieid', how='inner')

    s_users = df_rel_user_ratings['userid'].unique()
    s_movies = df_rel_user_ratings['movieid'].unique()
    s_ratings = range(df_rel_user_ratings['rating'].min(), df_rel_user_ratings['rating'].max()+1)
    user_index = {u: i for i, u in enumerate(s_users)}
    movie_index = {m: i for i, m in enumerate(s_movies)}
    rating_index = {r: i for i, r in enumerate(s_ratings)}
    tensor = np.zeros([len(s_users), len(s_movies), len(s_ratings)], dtype=np.int8)
    for i, row in df_rel_user_ratings.iterrows():
        tensor[user_index[row.userid]][movie_index[row.movieid]][rating_index[row.rating]] = 1
    legend = (s_users, s_movies, s_ratings)

    tensor_np = tensor
    tensor = tl.tensor(tensor_np)

    # The rating mode has only 2 values (ratings > 3) but R=5, so tensorly's ALS solve is singular without
    # a tiny ridge term (older tensorly tolerated it).
    _, factors = parafac(tensor, R, n_iter_max=100, init='svd', tol=1e-03, random_state=1, verbose=False, l2_reg=1e-6)

    user_clusters = AgglomerativeClustering(R).fit_predict(tl.to_numpy(factors[0]))
    given_user_cluster = user_clusters[user_index[userid]]
    df_user_clusters = pd.DataFrame({'userid': legend[0], 'cluster': user_clusters}).query('cluster == {}'.format(given_user_cluster))
    df_user_cluster_ratings = pd.merge(df_rel_user_ratings, df_user_clusters, on='userid')
    df_movie_avg_sum = _group_by_df('sum', df_user_cluster_ratings.groupby(['movieid'])['rating'].sum())
    df_movie_avg_count = _group_by_df('count', df_user_cluster_ratings.groupby(['movieid'])['rating'].count())
    df_movie_avg = pd.merge(df_movie_avg_sum, df_movie_avg_count, on='movieid', how='inner')
    df_movie_avg['avg_rating'] = df_movie_avg['sum']/df_movie_avg['count']

    df_movie_unseen = df_movie_avg[~df_movie_avg['movieid'].isin(set(df_all_user_movies['movieid']))]
    df_movies = pd.merge(df_movie_unseen, df_mlmovies, on='movieid').sort_values(['avg_rating'], ascending=[False])[['movieid', 'moviename']]
    return df_movies[['movieid', 'moviename']][:5]


def main():
    model = sys.argv[1]
    userid = int(sys.argv[2])
    df_mlratings = pd.read_csv(MLRATINGS_CSV)
    df_mlmovies = pd.read_csv(MLMOVIES_CSV)
    df_mltags = pd.read_csv(MLTAGS_CSV)
    recommendations = task1c(df_mlratings, df_mlmovies, userid, R=5, debug=len(sys.argv)>3)
    print('')
    print(recommendations.to_string(index=False))

    mltags_tfidf_df = task1a.TF_IDF(df_mlmovies, df_mltags)
    relevant_movies, non_relevant_movies = task2d.ask_user_input()
    user_movies = task1a.find_user_movies(userid)
    movies_feature_space = mltags_tfidf_df
    updated_relevant_movies = []
    updated_non_relevant_movies = []

    while (len(non_relevant_movies) > 0) or (len(relevant_movies) > 0):
        if len(relevant_movies) > 0:
            updated_relevant_movies = updated_relevant_movies + relevant_movies
        if len(non_relevant_movies) > 0:
            updated_non_relevant_movies = updated_non_relevant_movies + non_relevant_movies
        updated_list = task2d.find_updated_list(user_movies, movies_feature_space, updated_non_relevant_movies,
                                                updated_relevant_movies, recommendations, model)
        recommendations = task1a.display_result(df_mlmovies, updated_list)
        print(recommendations[['movieid', 'moviename']].to_string())
        relevant_movies, non_relevant_movies = task2d.ask_user_input()
if __name__ == '__main__':
    main()
