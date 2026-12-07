from __future__ import division
import os
from dateutil import parser
import datetime
import pandas as pd
import math
import numpy as np
import sys
import task2d
from sklearn.decomposition import PCA, TruncatedSVD

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')

def find_user_movies(userid):
    df = pd.read_csv(os.path.join(DATASET_DIR, 'mlratings.csv'))
    user_movies = df.loc[df['userid'] == userid]
    return user_movies

def load_csv(path,colList):
    df_to_return =  pd.read_csv(path,usecols=colList)
    return df_to_return

def join_df(left,right,join_type,key1,key2):
    joined_df = pd.merge(left,right,how=join_type,on=[key1,key2])
    return joined_df

def run_tf(df):
    tag_group_df = pd.DataFrame({'count':df.groupby(['movieid','tagid'])['tagid'].count()}).reset_index()
    tag_group_df_den = pd.DataFrame({'count_den':df.groupby(['movieid'])['tagid'].count()}).reset_index()
    tag_group_df = join_df(tag_group_df,tag_group_df_den,'inner','movieid','movieid')
    tag_group_df['tf'] = tag_group_df['count'] / tag_group_df['count_den']
    return tag_group_df[['movieid', 'tagid' , 'tf']]

def run_tfidf(df):
    numerator = df.movieid.nunique()
    tag_group_df = pd.DataFrame({'count':df.groupby(['tagid'])['movieid'].nunique()}).reset_index()
    tag_group_df = join_df(tag_group_df,df,'inner','tagid','tagid')
    tag_group_df['idf'] = tag_group_df['count'].map(lambda x: math.log(numerator/x))
    tag_group_df['tfidf'] = tag_group_df['tf'] * tag_group_df['idf']
    return tag_group_df[['movieid','tagid','tfidf']]

def calc_weight_timestamp(df):
    min_ts = min(df['timestamp'])
    max_ts = max(df['timestamp'])
    denominator = (max_ts - min_ts)
    df['ts_weight'] = (1 - (1/(1 + ((2*(df['timestamp'] - min_ts))/denominator))))
    return df

def column_wise_normalize(df):
    df_column_sum = df.sum(axis = 0)
    return df.divide(df_column_sum, axis=0)

def check_diff(df_old,df_new):
    difference = pd.DataFrame()
    difference['value'] = abs(df_old[0] - df_new[0])
    valueToCheck = difference.value.sum()
    if valueToCheck < .001:
        return False
    return True

def calc_vq(df):
    denominator = df.watchability.sum()
    df = pd.DataFrame({'seed_score':df.groupby(['userid','movieid'])['watchability'].sum()}).reset_index()
    df['prob'] = df['seed_score']/denominator
    return df
    
def display_result(mlmovies,uq):
    uq_movies = join_df(uq,mlmovies,'inner','movieid','movieid')
    uq_movies = uq_movies[['movieid','moviename',0]]
    uq_movies.columns=['movieid','moviename','rank_score'] 
    #uq_movies = uq_movies[:5]
    uq_movies = uq_movies.sort_values(['rank_score'], ascending=[False])
    uq_movies = uq_movies[:5]
    return uq_movies


if __name__ == "__main__":
    pd.set_option('display.max_columns',500)
    pd.set_option('display.width',1000)
    #pd.set_option('display.max_rows',1000)
    model = sys.argv[1]
    userid = int(sys.argv[2])
    mltags_global_df = load_csv(os.path.join(DATASET_DIR, 'mltags.csv'),['movieid','tagid'])
    mltags_tf_df = run_tf(mltags_global_df)
    mltags_tfidf_df = run_tfidf(mltags_tf_df)
    all_tags = pd.DataFrame({'tagid': mltags_global_df['tagid'].unique()})
    all_tags = all_tags.sort_values(['tagid'])
    temp_pivot = mltags_tfidf_df.pivot(index='movieid', columns='tagid', values='tfidf')
    temp_pivot.fillna(0, inplace=True)
    u, s, v = np.linalg.svd(temp_pivot.values, full_matrices=True)

    # Keep the components with singular value > 1 (s is sorted descending). Bounded, since every value
    # can be > 1; TruncatedSVD also needs fewer components than features.
    no_of_components = min(int((s > 1).sum()), temp_pivot.shape[1] - 1)
    svd = TruncatedSVD(n_components=no_of_components)
    svd.fit(temp_pivot)
    svd_transformed_data = svd.transform(temp_pivot.values)
    svd_inverse_transform_data = svd.inverse_transform(svd_transformed_data)
    final_inverse_transform_df = pd.DataFrame(svd_inverse_transform_data)
    final_inverse_transform_df = final_inverse_transform_df.rename(columns = dict(zip(final_inverse_transform_df.columns , all_tags['tagid'])))
    movie_movie_similarity = final_inverse_transform_df.dot(final_inverse_transform_df.transpose())
    movie_movie_similarity = column_wise_normalize(movie_movie_similarity)
    movie_movie_similarity.columns = temp_pivot.index
    movie_movie_similarity.index = temp_pivot.index

    mlratings_global_df = load_csv(os.path.join(DATASET_DIR, 'mlratings.csv'),['movieid','userid','rating','timestamp'])
    mlratings_global_df['timestamp'] = mlratings_global_df['timestamp'].map(lambda x:datetime.datetime.strptime(x,'%Y-%m-%d %H:%M:%S'))
    mlratings_global_df = calc_weight_timestamp(mlratings_global_df)

    mlratings_user_df = mlratings_global_df[(mlratings_global_df['userid'] == userid )]
    mlratings_user_df['watchability'] = mlratings_user_df['ts_weight'] * mlratings_user_df['rating']

    user_seed_df = mlratings_user_df.sort_values(by = 'watchability',ascending=False)
    sum_watchability = user_seed_df.watchability.sum()

    movies_user = mlratings_global_df[ (mlratings_global_df['userid'] == userid ) ]
    movies_user = movies_user['movieid']
    movies_to_remove = movies_user.values

    vq_temp = calc_vq(user_seed_df)
    temp = pd.DataFrame({'movieid': movie_movie_similarity.index})
    vq_temp = pd.merge(temp, vq_temp, on='movieid', how='left')
    vq_temp.fillna(0, inplace=True)

    vq = pd.DataFrame({0: vq_temp.prob.values}, index=vq_temp.movieid.values)

    #uqtemp = pd.DataFrame(0,index=movie_movie_similarity.index,columns = [[0]])
    zero_data = np.zeros(shape=len(vq.index))
    uqtemp = pd.DataFrame(zero_data,index=movie_movie_similarity.index)
    uq = vq.copy()

    while check_diff(uqtemp,uq):
        uqtemp = uq.copy()
        temp = movie_movie_similarity.dot(uq)
        uq = temp * 0.8 + 0.2 * vq

    uq = uq.sort_values(by=0,ascending=False).reset_index()
    uq = uq[~uq['movieid'].isin(movies_to_remove)]
    mlmovies = pd.read_csv(os.path.join(DATASET_DIR, 'mlmovies.csv'))
    uq_movies = display_result(mlmovies,uq)
    print(uq_movies[['movieid', 'moviename']])
    relevant_movies, non_relevant_movies = task2d.ask_user_input()
    user_movies = find_user_movies(userid)
    movies_feature_space = mltags_tfidf_df
    updated_relevant_movies = []
    updated_non_relevant_movies = []
    while (len(non_relevant_movies) > 0) or (len(relevant_movies) > 0):
        if len(relevant_movies) > 0 :
            updated_relevant_movies = updated_relevant_movies + relevant_movies
        if len(non_relevant_movies) > 0:
            updated_non_relevant_movies = updated_non_relevant_movies + non_relevant_movies
        #updated_list = task2d.find_updated_list(movies_feature_space,updated_non_relevant_movies,updated_relevant_movies,uq_movies, model)
        updated_list = task2d.find_updated_list(user_movies,movies_feature_space,updated_non_relevant_movies,updated_relevant_movies,uq_movies, model)
        uq_movies = display_result(mlmovies,updated_list)
        print (uq_movies[['movieid', 'moviename']])
        relevant_movies, non_relevant_movies = task2d.ask_user_input()
