#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pandas as pd
import sys
import math

from dateutil import parser
from common import decay_function, read_mltags, read_mlmovies, dataset_path

def TF(userid, df_mltags):
    df_mlt = df_mltags.query('userid == {}'.format(userid))
    if df_mlt.empty:
        raise Exception('No records for userid: {}'.format(userid))
    df_user_tags = pd.DataFrame({'tag_weight': df_mlt.groupby(['userid', 'tagid'])['timestamp_weight'].sum()}).reset_index()
    df_user_tagsum = pd.DataFrame({'tag_sum': df_user_tags.groupby(['userid'])['tag_weight'].sum()}).reset_index()
    df_user_tf = pd.merge(df_user_tags, df_user_tagsum, on='userid')
    df_user_tf['tf'] = df_user_tf['tag_weight']/df_user_tf['tag_sum']
    return df_user_tf[['userid', 'tagid', 'tf']]

def IDF(df_mltags):
    df_tag_user = pd.DataFrame({'present': df_mltags.groupby(['tagid', 'userid'])['userid'].count()}).reset_index()
    df_tag_frequency = pd.DataFrame({'frequency': df_tag_user.groupby(['tagid'])['userid'].count()}).reset_index()
    df_tag_frequency['idf'] = 1/df_tag_frequency['frequency']
    N = len(set(df_tag_user['userid']))
    df_tag_frequency['idf'] = df_tag_frequency['frequency'].map(lambda x: math.log(N/x))
    return df_tag_frequency[['tagid', 'idf']]

def TF_IDF(userid, df_mltags):
    tf = TF(userid, df_mltags)
    idf = IDF(df_mltags)
    tfidf = pd.merge(tf, idf, on='tagid')
    tfidf['tf_idf'] = tfidf['tf'] * tfidf['idf']
    return tfidf[['userid', 'tagid', 'tf_idf']]

def print_df(df):
    df = df.sort_values(['weight', 'tagid'], ascending=[False, True])
    genome_tags = pd.read_csv(dataset_path('genome-tags.csv'))
    genome_tags['tagid'] = genome_tags['tagId']
    tagname_weight = pd.merge(df, genome_tags, on='tagid')[['tag', 'weight']]
    print(tagname_weight.to_string(index=False))

def main(userid, model):
    df_mltags = read_mltags()
    if model.lower() == 'tf':
        w = TF(userid, df_mltags)
        w['weight'] = w['tf']
    elif model.lower() == 'tf-idf':
        w = TF_IDF(userid, df_mltags)
        w['weight'] = w['tf_idf']
    else:
        raise Exception('Unknown model: {}'.format(model))

    print_df(w)


if __name__ == '__main__':
    userid = int(sys.argv[1])
    model = sys.argv[2]
    try:
        main(userid, model)
    except Exception as e:
        print('Error: {}'.format(e))
