#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import pandas as pd
import sys
import math
from sklearn.decomposition import LatentDirichletAllocation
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

def join_df(left,right,join_type,key1,key2):
    joined_df = pd.merge(left,right,how=join_type,on=[key1,key2])
    return joined_df

def read_mlratings(userid):
    df = pd.read_csv(MLRATINGS_CSV)
    df = df.query('userid == {}'.format(userid)).copy()
    df['timestamp_abs'] = df['timestamp'].map(lambda x: parser.parse(x.split()[0]))
    minTs = df['timestamp_abs'].min()
    maxD = df['timestamp_abs'].max()-minTs
    df['timestamp_norm'] = (df['timestamp_abs'] - minTs)/maxD
    del df['timestamp_abs']
    return df

def find_user_movies(userid):
    df = pd.read_csv(os.path.join(DATASET_DIR, 'mlratings.csv'))
    user_movies = df.loc[df['userid'] == userid]
    return user_movies

def TF(df_mlmovies, df_mltags):
    df_movie_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_movie_tag_count = pd.DataFrame({'tag_count': df_movie_tags.groupby(['movieid', 'tagid'])['tagid'].count()}).reset_index()
    df_movie_tag_sum = pd.DataFrame({'tag_sum': df_movie_tag_count.groupby(['movieid'])['tag_count'].sum()}).reset_index()
    df_movie_tf = pd.merge(df_movie_tag_count, df_movie_tag_sum, on='movieid')
    df_movie_tf['tf'] = df_movie_tf['tag_count']/df_movie_tf['tag_sum']
    return df_movie_tf[['movieid', 'tagid', 'tf']]

def calculate_kl(row,row_other):
    df = pd.DataFrame({'row': row, 'row_other': row_other})
    df['kl_to_sum'] = df.apply(lambda x: (x.row * math.log(x.row/x.row_other)), axis=1)
    value_to_return = df['kl_to_sum'].sum()
    return abs(value_to_return)

def display_result(mlmovies, uq):
    uq_movies = join_df(uq, mlmovies, 'inner', 'movieid', 'movieid')
    uq_movies = uq_movies[['movieid', 'moviename', 0]]
    uq_movies.columns = ['movieid', 'moviename', 'rank']
    uq_movies = uq_movies.sort_values(['rank'], ascending=[False])
    uq_movies = uq_movies[:5]
    return uq_movies

def main():
    pd.set_option('display.max_columns',500)
    pd.set_option('display.width',1000)
    model = sys.argv[1]
    userid = int(sys.argv[2])
    df_mlmovies = pd.read_csv(MLMOVIES_CSV)
    df_mltags = pd.read_csv(MLTAGS_CSV)
    all_tags = pd.DataFrame({'tagid': df_mltags['tagid'].unique()})
    all_tags = all_tags.sort_values(['tagid'])
    df_mlratings_user = read_mlratings(userid)
    df_movie_tf = TF(df_mlmovies, df_mltags)
    df_movie_ratings_tf = pd.merge(df_mlratings_user, df_movie_tf, on='movieid')
    df_movie_ratings_tf = df_movie_ratings_tf[['movieid', 'tagid', 'tf', 'rating', 'timestamp_norm']]
    df = df_movie_ratings_tf
    df = df.drop(['rating', 'timestamp_norm'] , axis=1)
    df_pivot = df.pivot_table('tf',['movieid'],'tagid').fillna(0).reset_index()
    npz = np.zeros(df_pivot.shape[0], )
    df_zeros = pd.DataFrame({k: npz for k in set(all_tags['tagid']) - set(df_pivot.columns)})
    df_pivot = pd.concat([df_pivot, df_zeros], axis=1)

    df_user_movies_matrix = df_pivot.set_index('movieid')[all_tags['tagid']]
    df_pivot_all_movies = df_movie_tf.pivot_table('tf',['movieid'],'tagid').fillna(0)
    # df_other_movie_tf = df_movie_tf[~df_movie_tf['movieid'].isin(set(df_mlratings_user['movieid']))]
    # df_other_movie_pivot = df_other_movie_tf.pivot_table('tf', ['movieid'], 'tagid').fillna(0)
    no_of_components = 8
    lda = LatentDirichletAllocation(n_components=no_of_components)
    lda_transformed_data = lda.fit_transform(df_pivot_all_movies.values)
    lda_df = pd.DataFrame(lda_transformed_data)
    lda_df['movieid'] = df_mlmovies.movieid.unique()
    lda_df_other = lda_df[~lda_df['movieid'].isin(set(df['movieid']))] 
    lda_df_user = lda_df[lda_df['movieid'].isin(set(df['movieid']))]
    kl_rows = []

    for index, row in lda_df_user.iterrows():
        for index, row_other in lda_df_other.iterrows():
            kl = calculate_kl(row,row_other) 
            kl_rows.append({'movieid_user': int(row.movieid), 'movieid_other': int(row_other.movieid), 'kl': kl})
    kl_df = pd.DataFrame(kl_rows, columns=['movieid_user', 'movieid_other', 'kl'])

    # npz = np.zeros(df_other_movie_pivot.shape[0], )
    # df_zeros = pd.DataFrame({k: npz for k in set(all_tags['tagid']) - set(df_other_movie_pivot.columns)})

    kl_df = kl_df.rename(columns={'movieid_other': 'movieid'})
    final = pd.merge(kl_df,df_mlmovies,how='inner',on='movieid') 
    final = final.sort_values(by='kl', ascending=True)
    final = final.drop(['kl','movieid_user','year','genres'],axis=1)
    final = final[:5]
    print(final)

    relevant_movies, non_relevant_movies = task2d.ask_user_input()
    user_movies = find_user_movies(userid)
    lda_df_other.index = list(lda_df_other.movieid)
    lda_df_other = lda_df_other.drop('movieid',axis=1)
    movies_feature_space = lda_df_other
    updated_relevant_movies = []
    updated_non_relevant_movies = []

    while (len(non_relevant_movies) > 0) or (len(relevant_movies) > 0):
        relevant_movies = list(map(int, relevant_movies))
        non_relevant_movies = list(map(int, non_relevant_movies))
        if len(relevant_movies) > 0:
            updated_relevant_movies = updated_relevant_movies + relevant_movies
        if len(non_relevant_movies) > 0:
            updated_non_relevant_movies = updated_non_relevant_movies + non_relevant_movies
        updated_list = task2d.find_updated_list(user_movies, movies_feature_space, updated_non_relevant_movies,updated_relevant_movies, final, model)
        updated_list.columns = ['movieid', 0]
        final = display_result(df_mlmovies, updated_list)
        print(final[['movieid', 'moviename']].to_string())
        relevant_movies, non_relevant_movies = task2d.ask_user_input()

if __name__ == '__main__':
    main()
