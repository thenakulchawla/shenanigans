#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import sys
import math
import numpy as np

from dateutil import parser
from common import decay_function, read_mltags, read_mlmovies, dataset_path

def group_by_df(target, group_by):
    return pd.DataFrame({target: group_by}).reset_index()

def TF(df_mlmovies, df_mltags):
    df_movie_genre_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_genre_tags = pd.DataFrame({'tag_weight': df_movie_genre_tags.groupby(['genre', 'tagid'])['timestamp_weight'].sum()}).reset_index()
    df_genre_tagsum = pd.DataFrame({'tag_sum': df_genre_tags.groupby(['genre'])['tag_weight'].sum()}).reset_index()
    df_genre_tf = pd.merge(df_genre_tags, df_genre_tagsum, on='genre')
    df_genre_tf['tf'] = df_genre_tf['tag_weight']/df_genre_tf['tag_sum']
    return df_genre_tf[['genre', 'tagid', 'tf']]

def IDF(df_mlmovies, df_mltags):
    df_movie_genre_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_tag_genre_movie = pd.DataFrame({'present': df_movie_genre_tags.groupby(['tagid', 'genre', 'movieid'])['movieid'].count()}).reset_index()
    df_tag_genre = pd.DataFrame({'present1': df_tag_genre_movie.groupby(['tagid', 'genre'])['movieid'].count()}).reset_index()
    df_tag_frequency = pd.DataFrame({'frequency': df_tag_genre.groupby(['tagid'])['genre'].count()}).reset_index()
    N = len(set(df_tag_genre['genre']))
    df_tag_frequency['idf'] = df_tag_frequency['frequency'].map(lambda x: math.log(N/x))
    return df_tag_frequency[['tagid', 'idf']]

def TF_IDF(df_movie_actors, df_mltags):
    tf = TF(df_movie_actors, df_mltags)
    idf = IDF(df_movie_actors, df_mltags)
    tfidf = pd.merge(tf, idf, on='tagid')
    tfidf['tf_idf'] = tfidf['tf'] * tfidf['idf']
    return tfidf[['genre', 'tagid', 'tf_idf']]

def P_DIFF1(df_mlmovies, df_mltags, genre1, genre2):
    df_movie_genre_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_genre_tag_movies = group_by_df('present', df_movie_genre_tags.groupby(['genre', 'tagid', 'movieid'])['movieid'].count())

    df_genre1_tag_movies = df_genre_tag_movies[df_genre_tag_movies.genre == genre1]
    r = group_by_df('r', df_genre1_tag_movies.groupby(['tagid'])['movieid'].count())

    m = group_by_df('present', df_genre_tag_movies.groupby(['tagid', 'movieid'])['movieid'].count())
    m = group_by_df('m', m.groupby(['tagid'])['movieid'].count())

    df_tag_genre = pd.merge(r, m, on='tagid', how='left')
    df_tag_genre.fillna(0, inplace=True)
    df_tag_genre = df_tag_genre[['tagid', 'r', 'm']]
    R = len(df_mlmovies.query('genre == "%s"'%(genre1))['movieid'].unique())
    M = len(df_mlmovies['movieid'].unique())
    def f(record):
        if genre1 == genre2:
            return -np.inf
        if record.r == record.m:
            return np.inf
        if record.m == M:
            return -np.inf
        epsilon = 0.1
        l_numerator = record.r / max(R - record.r, epsilon)
        l_denom = (record.m-record.r) / (M-record.m-R+record.r)
        abs_c = abs(record.r/R - ((record.m-record.r) / (M-R)))
        w = math.log(l_numerator/l_denom) * abs_c
        return w

    df_tag_genre['p_diff1'] = df_tag_genre.apply(f, axis=1)
    return df_tag_genre

def P_DIFF2(df_mlmovies, df_mltags, genre1, genre2):
    df_movie_genre_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_genre_tag_movies = group_by_df('present', df_movie_genre_tags.groupby(['genre', 'tagid', 'movieid'])['movieid'].count())

    R = len(df_mlmovies.query('genre == "%s"'%(genre2))['movieid'].unique())
    M = len(df_mlmovies['movieid'].unique())

    df_genre2_tag_movies = df_genre_tag_movies[df_genre_tag_movies.genre == genre2]
    rr = group_by_df('rr', df_genre2_tag_movies.groupby(['tagid'])['movieid'].count())

    m = group_by_df('present', df_genre_tag_movies.groupby(['tagid', 'movieid'])['movieid'].count())
    mm = group_by_df('mm', m.groupby(['tagid'])['movieid'].count())

    df_tag_genre = pd.merge(rr, mm, on='tagid', how='left')
    df_tag_genre.fillna(R, inplace=True)

    df_tag_genre['r'] = R - df_tag_genre.rr
    df_tag_genre['m'] = M - df_tag_genre.mm
    df_tag_genre = df_tag_genre[['tagid', 'r', 'm']]

    def f(record):
        if genre1 == genre2:
            return -np.inf
        if record.r == R:
            return np.inf
        if (M - record.m - R + record.r) == 0:
            return -np.inf
        l_numerator = record.r/(R-record.r)
        l_denom = (record.m - record.r)/(M - record.m - R + record.r)
        abs_c = abs(record.r/R - (record.m - record.r)/(M - R))
        return math.log(l_numerator/l_denom) * abs_c

    df_tag_genre['p_diff2'] = df_tag_genre.apply(f, axis=1)
    return df_tag_genre

def print_df(df):
    df = df.sort_values(['weight', 'tagid'], ascending=[False, True])
    genome_tags = pd.read_csv(dataset_path('genome-tags.csv'))
    genome_tags['tagid'] = genome_tags['tagId']
    tagname_weight = pd.merge(df, genome_tags, on='tagid')[['tag', 'weight']]
    print(tagname_weight.to_string(index=False))


def main(genre1, genre2, model):
    df_mltags = read_mltags()
    df_mlmovies = read_mlmovies()
    df_mlmovies = df_mlmovies.query('genre == "%s" | genre == "%s"' % (genre1, genre2))
    if df_mlmovies.empty:
        raise Exception('No records for genres: {}'.format((genre1, genre2)))

    if model.lower() == 'tf-idf-diff':
        w = TF_IDF(df_mlmovies, df_mltags)
        w = w.rename(columns={'tf_idf': 'weight'})
        w = w[w.genre == genre1]
    elif model.lower() == 'p-diff1':
        w = P_DIFF1(df_mlmovies, df_mltags, genre1, genre2)
        w = w.rename(columns={'p_diff1': 'weight'})
    elif model.lower() == 'p-diff2':
        w = P_DIFF2(df_mlmovies, df_mltags, genre1, genre2)
        w = w.rename(columns={'p_diff2': 'weight'})
    else:
        raise Exception('Unknown model: {}'.format(model))

    print_df(w)


if __name__ == '__main__':
    genre1 = sys.argv[1]
    genre2 = sys.argv[2]
    model  = sys.argv[3]
    try:
        main(genre1, genre2, model)
    except Exception as e:
        print('Error: {}'.format(e))
