#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import pandas as pd
import sys
import math
import pdb
from sklearn.decomposition import PCA, TruncatedSVD
# from sklearn.decomposition import LatentDirichletAllocation
import numpy as np
import task2d


from dateutil import parser

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')
MLTAGS_CSV = os.path.join(DATASET_DIR, 'mltags.csv')
MLMOVIES_CSV = os.path.join(DATASET_DIR, 'mlmovies.csv')
MLRATINGS_CSV = os.path.join(DATASET_DIR, 'mlratings.csv')
GENOME_TAGS_CSV = os.path.join(DATASET_DIR, 'genome-tags.csv')

decay_function = lambda x: 1.5 - 1./(1+x)

def find_user_movies(userid):
    df = pd.read_csv(os.path.join(DATASET_DIR, 'mlratings.csv'))
    user_movies = df.loc[df['userid'] == userid]
    return user_movies

def read_mlratings(userid):
    df = pd.read_csv(MLRATINGS_CSV)
    df = df.query('userid == {}'.format(userid)).copy()
    df['timestamp_abs'] = df['timestamp'].map(lambda x: parser.parse(x))
    minTs = df['timestamp_abs'].min()
    maxD = df['timestamp_abs'].max()-minTs
    df['timestamp_norm'] = (df['timestamp_abs'] - minTs)/maxD
    del df['timestamp_abs']
    return df

def TF(df_mlmovies, df_mltags):
    df_movie_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_movie_tag_count = pd.DataFrame({'tag_count': df_movie_tags.groupby(['movieid', 'tagid'])['tagid'].count()}).reset_index()
    df_movie_tag_sum = pd.DataFrame({'tag_sum': df_movie_tag_count.groupby(['movieid'])['tag_count'].sum()}).reset_index()
    df_movie_tf = pd.merge(df_movie_tag_count, df_movie_tag_sum, on='movieid')
    df_movie_tf['tf'] = df_movie_tf['tag_count']/df_movie_tf['tag_sum']
    return df_movie_tf[['movieid', 'tagid', 'tf']]

def IDF(df_mlmovies, df_mltags):
    df_movie_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_tag_movie = pd.DataFrame({'present': df_movie_tags.groupby(['tagid', 'movieid'])['movieid'].count()}).reset_index()
    df_tag_frequency = pd.DataFrame({'frequency': df_tag_movie.groupby(['tagid'])['movieid'].count()}).reset_index()
    N = len(set(df_tag_movie['movieid']))
    df_tag_frequency['idf'] = df_tag_frequency['frequency'].map(lambda x: math.log(N/x))
    return df_tag_frequency[['tagid', 'idf']]

def TF_IDF(df_mlmovies, df_mltags):
    tf = TF(df_mlmovies, df_mltags)
    idf = IDF(df_mlmovies, df_mltags)
    tfidf = pd.merge(tf, idf, on='tagid')
    tfidf['tfidf'] = tfidf['tf'] * tfidf['idf']
    return tfidf[['movieid', 'tagid', 'tfidf']]

def calculate_l2_error(df1, df2):
    df3 = df2.reset_index()
    del df3['index']
    df = pd.concat([df1, df3], axis=1)
    def l2(x):
        x1 = x.values[:int(len(x)/2)]
        x2 = x.values[int(len(x)/2):]
        diff = x1-x2
        return np.matmul(np.transpose(diff), diff)

    reconstruction_error = df.apply(l2, axis=1)
    df_error = pd.DataFrame({'error': reconstruction_error})
    return df_error

def join_df(left, right, join_type, key1, key2):
        joined_df = pd.merge(left, right, how=join_type, on=[key1, key2])
        return joined_df

def display_result(mlmovies, uq):
        uq_movies = join_df(uq, mlmovies, 'inner', 'movieid', 'movieid')
        uq_movies = uq_movies[['movieid', 'moviename', 0]]
        uq_movies.columns = ['movieid', 'moviename', 'rank']
        uq_movies = uq_movies.sort_values(['rank'], ascending=[False])
        uq_movies = uq_movies[:5]
        return uq_movies

def main():
    model = sys.argv[1]
    userid = int(sys.argv[2])
    #userid = 125
    df_mlmovies = pd.read_csv(MLMOVIES_CSV)
    df_mltags = pd.read_csv(MLTAGS_CSV)
    all_tags = pd.DataFrame({'tagid': df_mltags['tagid'].unique()})
    all_tags = all_tags.sort_values(['tagid'])
    df_mlratings_user = read_mlratings(userid)
    df_movie_tf = TF(df_mlmovies, df_mltags)
    df_movie_ratings_tf = pd.merge(df_mlratings_user, df_movie_tf, on='movieid')
    df_movie_ratings_tf = df_movie_ratings_tf[['movieid', 'tagid', 'tf', 'rating', 'timestamp_norm']]
    df = df_movie_ratings_tf
    df['boost'] = df.apply(lambda x: int(round(x.rating*10 * decay_function(x.timestamp_norm))), axis=1)
    df = df.drop(['rating', 'timestamp_norm'] , axis=1)
    df_pivot = df.pivot_table('tf',['movieid','boost'],'tagid').fillna(0).reset_index()
    npz = np.zeros(df_pivot.shape[0], )
    df_zeros = pd.DataFrame({k: npz for k in set(all_tags['tagid']) - set(df_pivot.columns)})
    df_pivot = pd.concat([df_pivot, df_zeros], axis=1)

    df_boosted = df_pivot.reindex(df_pivot.index.repeat(df_pivot.boost))
    df_boosted = df_boosted.drop(['boost'] , axis=1)
    df_user_movies_matrix = df_boosted.set_index('movieid')[all_tags['tagid']]

    df_other_movie_tf = df_movie_tf[~df_movie_tf['movieid'].isin(set(df_mlratings_user['movieid']))]
    df_other_movie_pivot = df_other_movie_tf.pivot_table('tf', ['movieid'], 'tagid').fillna(0)
    npz = np.zeros(df_other_movie_pivot.shape[0], )
    df_zeros = pd.DataFrame({k: npz for k in set(all_tags['tagid']) - set(df_other_movie_pivot.columns)})
    df_other_movie_pivot = df_other_movie_pivot.reset_index()
    df_other_movie_pivot = pd.concat([df_other_movie_pivot, df_zeros], axis=1)
    df_other_movies_matrix = df_other_movie_pivot[all_tags['tagid']]
    u, s, v = np.linalg.svd(df_user_movies_matrix.values, full_matrices=True)

    # Keep the components with singular value > 1 (s is sorted descending). Bounded, since every value
    # can be > 1; TruncatedSVD and PCA need fewer components than the matrix's smaller side.
    no_of_components = min(int((s > 1).sum()), min(df_user_movies_matrix.shape) - 1)

    if model == 'SVD':
        svd = TruncatedSVD(n_components=no_of_components)
        svd.fit(df_user_movies_matrix)
        svd_transformed_data = svd.transform(df_other_movies_matrix.values)
        svd_inverse_transform_data = svd.inverse_transform(svd_transformed_data)
        final_inverse_transform_df = pd.DataFrame(svd_inverse_transform_data)
        final_inverse_transform_df = final_inverse_transform_df.rename(columns = dict(zip(final_inverse_transform_df.columns , all_tags['tagid'])))
    elif model == 'PCA':
        pca = PCA(n_components=no_of_components)
        pca.fit(df_user_movies_matrix)
        pca_transformed_data = pca.transform(df_other_movies_matrix.values)
        pca_inverse_transform_data = pca.inverse_transform(pca_transformed_data)
        final_inverse_transform_df = pd.DataFrame(pca_inverse_transform_data)
        final_inverse_transform_df = final_inverse_transform_df.rename(columns = dict(zip(final_inverse_transform_df.columns , all_tags['tagid'])))

    l2_error_df = calculate_l2_error(final_inverse_transform_df,df_other_movies_matrix)
    l2_error_df['movieid'] = df_other_movie_pivot['movieid']
    recommendations = pd.merge(l2_error_df, df_mlmovies, on='movieid', how='inner').sort_values(['error'])[['movieid','moviename', 'error']].iloc[:5]
    # print(pd.merge(df_mlratings_user, df_mlmovies, on='movieid', how='inner')[['moviename', 'rating', 'timestamp']].sort_values(['rating']))
    print(recommendations[['movieid', 'moviename']].to_string())

    mltags_tfidf_df = TF_IDF(df_mlmovies,df_mltags)
    relevant_movies, non_relevant_movies = task2d.ask_user_input()
    user_movies = find_user_movies(userid)
    movies_feature_space = mltags_tfidf_df
    updated_relevant_movies = []
    updated_non_relevant_movies = []

    while (len(non_relevant_movies) > 0) or (len(relevant_movies) > 0):
        if len(relevant_movies) > 0:
            updated_relevant_movies = updated_relevant_movies + relevant_movies
        if len(non_relevant_movies) > 0:
            updated_non_relevant_movies = updated_non_relevant_movies + non_relevant_movies
        updated_list = task2d.find_updated_list(user_movies, movies_feature_space, updated_non_relevant_movies,updated_relevant_movies, recommendations, model)
        recommendations = display_result(df_mlmovies, updated_list)
        print(recommendations[['movieid', 'moviename']].to_string())
        relevant_movies, non_relevant_movies = task2d.ask_user_input()

if __name__ == '__main__':
    main()
