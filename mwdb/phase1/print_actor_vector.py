#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import sys
import math

from dateutil import parser

from common import decay_function, read_mltags, dataset_path

def TF(actorid, df_movie_actors, df_mltags):
    df_a = df_movie_actors.query('actorid == {}'.format(actorid))
    if df_a.empty:
        raise Exception('No records for actorid: {}'.format(actorid))
    df_movie_actor_tags = pd.merge(df_a, df_mltags, on='movieid')
    df_movie_actor_tags['rank_weight'] = 1/df_movie_actor_tags['actor_movie_rank']
    df_movie_actor_tags['weight'] = df_movie_actor_tags['rank_weight'] * df_movie_actor_tags['timestamp_weight']
    df_actor_tags = pd.DataFrame({'tag_weight': df_movie_actor_tags.groupby(['actorid', 'tagid'])['weight'].sum()}).reset_index()
    df_actor_tagsum = pd.DataFrame({'tag_sum': df_actor_tags.groupby(['actorid'])['tag_weight'].sum()}).reset_index()
    df_actor_tf = pd.merge(df_actor_tags, df_actor_tagsum, on='actorid')
    df_actor_tf['tf'] = df_actor_tf['tag_weight']/df_actor_tf['tag_sum']
    return df_actor_tf[['actorid', 'tagid', 'tf']]

def IDF(df_movie_actors, df_mltags):
    df_movie_actor_tags = pd.merge(df_movie_actors, df_mltags, on='movieid')
    df_tag_actor = pd.DataFrame({'present': df_movie_actor_tags.groupby(['tagid', 'actorid'])['actorid'].count()}).reset_index()
    df_tag_frequency = pd.DataFrame({'frequency': df_tag_actor.groupby(['tagid'])['actorid'].count()}).reset_index()
    N = len(set(df_tag_actor['actorid']))
    df_tag_frequency['idf'] = df_tag_frequency['frequency'].map(lambda x: math.log(N/x))
    return df_tag_frequency[['tagid', 'idf']]

def TF_IDF(actorid, df_movie_actors, df_mltags):
    tf = TF(actorid, df_movie_actors, df_mltags)
    idf = IDF(df_movie_actors, df_mltags)
    tfidf = pd.merge(tf, idf, on='tagid')
    tfidf['tf_idf'] = tfidf['tf'] * tfidf['idf']
    return tfidf[['actorid', 'tagid', 'tf_idf']]

def print_df(df):
    df = df.sort_values(['weight', 'tagid'], ascending=[False, True])
    genome_tags = pd.read_csv(dataset_path('genome-tags.csv'))
    genome_tags['tagid'] = genome_tags['tagId']
    tagname_weight = pd.merge(df, genome_tags, on='tagid')[['tag', 'weight']]
    print(tagname_weight.to_string(index=False))

def main(actorId, model):
    df_movie_actors = pd.read_csv(dataset_path('movie-actor.csv'))
    df_mltags = read_mltags()
    if model.lower() == 'tf':
        w = TF(actorId, df_movie_actors, df_mltags)
        w['weight'] = w['tf']
    elif model.lower() == 'tf-idf':
        w = TF_IDF(actorId, df_movie_actors, df_mltags)
        w['weight'] = w['tf_idf']
    else:
        raise Exception('Unknown model: {}'.format(model))

    print_df(w)


if __name__ == '__main__':
    actorId = int(sys.argv[1])
    model = sys.argv[2]
    try:
        main(actorId, model)
    except Exception as e:
        print('Error: {}'.format(e))
