#!/usr/bin/python
from __future__ import division
import pandas as pd
import math
import sys
import numpy as np
import os
from sklearn.decomposition import PCA, TruncatedSVD, LatentDirichletAllocation


# The dataset is shared with phase1; resolve it from this file so the script works from any directory.
DATASET_ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase1', 'phase1_dataset')

# Import the datasets
mlmovies_table = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'mlmovies.csv'))
movie_actor = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'movie-actor.csv'))

np.set_printoptions(threshold=sys.maxsize)


# METHOD TO MERGE REQUIRED TABLES
def preprocessing(genre):
    df = pd.merge(mlmovies_table, movie_actor, 'inner', on='movieid')
    s = df['genres'].str.split('|', expand=True).stack()
    s.index = s.index.droplevel(-1)
    s.name = 'genre'
    del df['genres']
    df = df.join(s)
    return df[df.genre == genre]


def movie_actor_rank_weight(table):
    table['movie_actor_rank_weight'] = 1/table.actor_movie_rank


def tf(table):
    tf_table = pd.DataFrame({'tf_num': table.groupby(['movieid','actorid'])['movie_actor_rank_weight'].sum()}).reset_index()
    tf_denom_table = pd.DataFrame({'den': tf_table.groupby(['movieid'])['tf_num'].sum()}).reset_index()
    tf_table = pd.merge(tf_table, tf_denom_table, 'inner', on='movieid')
    tf_table['tf'] = tf_table['tf_num']/tf_table['den']
    return tf_table


def calculate_tfidf(tf, table):
    numerator = len(table.movieid.unique())
    b = pd.DataFrame({'x': table.groupby(['movieid', 'actorid'])['actorid'].count()}).reset_index()
    c = pd.DataFrame({'x': b.groupby(['actorid'])['movieid'].count()}).reset_index()
    tfidf_table = pd.merge(tf, c, 'inner', on='actorid')
    tfidf_table['tf_idf'] = tfidf_table['tf']*tfidf_table['x'].apply(lambda x: math.log(numerator / x))
    return tfidf_table


def transform(table):
    df = pd.DataFrame(data = np.zeros((table.movieid.nunique(), table.actorid.nunique())), index=table.movieid.unique(),
                      columns=table.actorid.unique())

    def funky(row):
        df.at[row.movieid,row.actorid] = row.tf_idf

    table.apply(funky,axis=1)
    return df


def transform_lda(table):
    df = pd.DataFrame(data = np.zeros((table.movieid.nunique(), table.actorid.nunique())), index=table.movieid.unique(),
                      columns=table.actorid.unique())

    def funky(row):
        df.at[row.movieid,row.actorid] = 1

    table.apply(funky,axis=1)
    return df


def find_pca(table):
    pca = PCA(n_components=5)
    pca.fit(table)
    return pca.components_


def find_svd(table):
    svd = TruncatedSVD(n_components=5)
    svd.fit(table)
    return svd.components_


def find_lda(table):
    lda = LatentDirichletAllocation(n_components=5)
    lda.fit(table)
    return lda.components_


if __name__ == "__main__":
    genre = sys.argv[1]
    model = sys.argv[2]
    table=preprocessing(genre)

    if model == "LDA":
        final_table = transform_lda(table)
    else:
        movie_actor_rank_weight(table=table)
        tf_table=tf(table)
        tfidf_table=calculate_tfidf(tf_table,table)
        final_table = transform(tfidf_table[['movieid','actorid','tf_idf']])

    if model == "PCA":
        ans = np.array(find_pca(final_table))
    elif model == "LDA":
        ans = (np.array(find_lda(final_table)))
    elif model == "SVD":
        ans = np.array(find_svd(final_table))

    print (ans)





