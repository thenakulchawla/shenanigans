#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import sys
import math

from dateutil import parser
from common import decay_function, read_mltags, read_mlmovies, dataset_path

def TF(genre, df_mlmovies, df_mltags):
    df_ml = df_mlmovies.query('genre == "{}"'.format(genre))
    if df_ml.empty:
        raise Exception('No records for genre: {}'.format(genre))
    df_movie_genre_tags = pd.merge(df_ml, df_mltags, on='movieid')
    df_genre_tags = pd.DataFrame({'tag_weight': df_movie_genre_tags.groupby(['genre', 'tagid'])['timestamp_weight'].sum()}).reset_index()
    df_genre_tagsum = pd.DataFrame({'tag_sum': df_genre_tags.groupby(['genre'])['tag_weight'].sum()}).reset_index()
    df_genre_tf = pd.merge(df_genre_tags, df_genre_tagsum, on='genre')
    df_genre_tf['tf'] = df_genre_tf['tag_weight']/df_genre_tf['tag_sum']
    return df_genre_tf[['genre', 'tagid', 'tf']]

def IDF(df_mlmovies, df_mltags):
    df_movie_genre_tags = pd.merge(df_mlmovies, df_mltags, on='movieid')
    df_tag_genre = pd.DataFrame({'present': df_movie_genre_tags.groupby(['tagid', 'genre'])['genre'].count()}).reset_index()
    df_tag_frequency = pd.DataFrame({'frequency': df_tag_genre.groupby(['tagid'])['genre'].count()}).reset_index()
    N = len(set(df_tag_genre['genre']))
    df_tag_frequency['idf'] = df_tag_frequency['frequency'].map(lambda x: math.log(N/x))
    return df_tag_frequency[['tagid', 'idf']]

def TF_IDF(genre, df_movie_actors, df_mltags):
    tf = TF(genre, df_movie_actors, df_mltags)
    idf = IDF(df_movie_actors, df_mltags)
    tfidf = pd.merge(tf, idf, on='tagid')
    tfidf['tf_idf'] = tfidf['tf'] * tfidf['idf']
    return tfidf[['genre', 'tagid', 'tf_idf']]

def print_df(df):
    df = df.sort_values(['weight', 'tagid'], ascending=[False, True])
    genome_tags = pd.read_csv(dataset_path('genome-tags.csv'))
    genome_tags['tagid'] = genome_tags['tagId']
    tagname_weight = pd.merge(df, genome_tags, on='tagid')[['tag', 'weight']]
    print(tagname_weight.to_string(index=False))

def main(genre, model):
    df_mlmovies = read_mlmovies()
    df_mltags = read_mltags()
    if model.lower() == 'tf':
        w = TF(genre, df_mlmovies, df_mltags)
        w['weight'] = w['tf']
    elif model.lower() == 'tf-idf':
        w = TF_IDF(genre, df_mlmovies, df_mltags)
        w['weight'] = w['tf_idf']
    else:
        raise Exception('Unknown model: {}'.format(model))

    print_df(w)


if __name__ == '__main__':
    genre = (sys.argv[1])
    model = sys.argv[2]
    try:
        main(genre, model)
    except Exception as e:
        print('Error: {}'.format(e))
