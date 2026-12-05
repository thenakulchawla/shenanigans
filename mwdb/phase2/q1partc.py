from __future__ import division
import pandas as pd
import sys
import math
import dateutil.parser as parser
import numpy as np
import os
from sklearn.decomposition import PCA, TruncatedSVD, LatentDirichletAllocation


# The dataset is shared with phase1; resolve it from this file so the script works from any directory.
DATASET_ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase1', 'phase1_dataset')

# Read from csv files
mltags_table = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'mltags.csv'))
movie_actor_table = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'movie-actor.csv'))
genome_tags = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'genome-tags.csv'))
genome_tags = genome_tags.rename(columns={'tagId':'tagid'})
imdb_actor_info = pd.read_csv(os.path.join(DATASET_ROOT_PATH, 'imdb-actor-info.csv')).rename(columns={'actorid': 'id'})[['id','name']]


# METHOD TO MERGE REQUIRED TABLES
def preprocessing():
    movie_actor_tag_table = pd.merge(movie_actor_table, mltags_table, 'outer', on='movieid')
    movie_actor_tag_table = pd.merge(movie_actor_tag_table, genome_tags, 'outer', on='tagid')
    # timestamp is a datetime column (dropped later); pandas won't fill it with 0
    movie_actor_tag_table.fillna({c: 0 for c in movie_actor_tag_table.columns if c != 'timestamp'}, inplace=True)
    return movie_actor_tag_table


# METHOD TO ASSIGN RANK TO ACTOR-MOVIE-RANK AND THEN TOTAL COMBINED WEIGHT
# IS CALCULATED BY MULTIPLYING BOTH THE WEIGHTS
def movie_actor_rank_weight():
    table['movie_actor_rank_weight'] = 1/table.actor_movie_rank
    del table['tag_deltas']
    table['w1xw2'] = table['tag_weights'] * table['movie_actor_rank_weight']
    del table['tag_weights']
    del table['movie_actor_rank_weight']
    del table['timestamp']


# METHOD TO ASSIGN WEIGHTS CORRESPONDING TO THE TIME STAMP
# EXPLANATION OF THE METHOD OF ASSIGNING THE WEIGHTS IS IN THE REPORT
def tag_weight(df):
    df.timestamp = df.timestamp.apply(lambda x: parser.parse(x))
    min_value = df.timestamp.min()
    max_value = df.timestamp.max()
    df['tag_deltas'] = (df.timestamp-min_value)*2/(max_value-min_value)
    df['tag_weights'] = 1 - (1/(1+df.tag_deltas))


# METHOD TO CALCULATE TF
def calculate_tf():
    tf_table = pd.DataFrame({'tf_num': table.groupby(['tagid','actorid'])['w1xw2'].sum()}).reset_index()
    tf_denom_table = pd.DataFrame({'den': tf_table.groupby(['actorid'])['tf_num'].sum()}).reset_index()
    tf_table = pd.merge(tf_table, tf_denom_table, 'inner', on='actorid')
    tf_table['tf'] = tf_table['tf_num']/tf_table['den']
    return tf_table


# idf = total number of actors/total number of actors with tag t
# METHOD TO CALCULATE TF-IDF-DIFF
# The tf is multiplied by the idf value in this function
def calculate_tfidf():
    tf = calculate_tf()
    numerator = len(table.actorid.unique())
    b = pd.DataFrame({'x': table.groupby(['actorid', 'tagid'])['tagid'].count()}).reset_index()
    b.x = 1
    c = pd.DataFrame({'x': b.groupby(['tagid'])['x'].count()}).reset_index()
    tfidf_table = pd.merge(tf, c, 'inner', on='tagid')
    tfidf_table['tf_idf'] = tfidf_table['tf']*tfidf_table['x'].apply(lambda x: math.log(numerator / x))
    return tfidf_table[['actorid', 'tagid', 'tf_idf']]


# METHOD TO CREATE A DATAFRAME WHICH HAS LIST OF ALL ACTORS IN TF-IDF SPACE
def transform():
    df = pd.DataFrame(data = np.zeros((table.actorid.nunique(), table.tagid.nunique())), index=table.actorid.unique(),
                      columns=table.tagid.unique())

    def funky(row):
        df.at[row.actorid,row.tagid] = row.tf_idf

    tfidf_table.apply(funky,axis=1)
    return df


# METHOD TO CALCULATE TF_IDF_SIMILARITY
def tfidf_similarity():
    return find_similarity(actor_tag_matrix)


# METHOD TO CALCULATE SVD ON ACTORS IN TF-IDF SPACE AND THEN COMPUTE SIMILARITY
def svd_similarity(num_components):
    svd = TruncatedSVD(n_components=num_components)
    svd.fit(actor_tag_matrix)
    U = svd.transform(actor_tag_matrix)
    return sim_fn(U, num_components)


# GENERIC METHOD TO COMPUTE SIMILARITY
def sim_fn(U, num_components):
    df = pd.DataFrame(data=np.zeros((table.actorid.nunique(), num_components)), index=table.actorid.unique(),
                      columns=[i for i in range(1, num_components + 1)])

    for i in range(num_components):
        df[df.columns[i]] = U[:, i]
    return find_similarity(df)


# METHOD TO CALCULATE PCA ON ACTORS IN TF-IDF SPACE AND THEN COMPUTE SIMILARITY
def pca_similarity(num_components):
    pca = PCA(n_components=num_components)
    pca.fit(actor_tag_matrix)
    U = pca.transform(actor_tag_matrix)
    return sim_fn(U,num_components)


# METHOD TO CALCULATE LDA ON ACTORS IN TAG SPACE AND THEN COMPUTE SIMILARITY
def lda_similarity(num_components):
    lda = LatentDirichletAllocation(n_components=num_components)
    lda.fit(actor_tag_matrix)
    U = lda.transform(actor_tag_matrix)
    return sim_fn(U,num_components)


# METHOD TO COMPUTE DOT PRODUCT TO FIND SIMILARITY
def find_similarity(df):
    sim_matrix = df.dot(df.T)
    sim_matrix_actor = sim_matrix.loc[[actorid]]
    sim_matrix_actor = sim_matrix_actor.sort_values(by=actorid, ascending=False, axis=1)
    sim_matrix_actor = sim_matrix_actor.drop(columns=actorid)
    return sim_matrix_actor[sim_matrix_actor.columns[0:10]]


# GENERATE ACTOR TAG SPACE DATAFRAME USED BY LDA
def generate_actor_tag_matrix():
    df = pd.DataFrame(data=np.zeros((table.actorid.nunique(), table.tagid.nunique())), index=table.actorid.unique(),
                      columns=table.tagid.unique())

    def funky(row):
        df.at[row.actorid, row.tagid] = 1

    table.apply(funky,axis=1)
    return df


if __name__ == "__main__":
    actorid = sys.argv[1]
    model = sys.argv[2]
    if model != "TF-IDF" and model != "SVD" and model != "PCA" and model != "LDA":
        exit()
    ###### Preprocessing steps ##########
    actorid = int(actorid)
    #import pdb
    #pdb.set_trace()
    if actorid not in imdb_actor_info['id'].unique():
        exit()
    tag_weight(df=mltags_table)
    table = preprocessing()
    movie_actor_rank_weight()
    #####################################
    if model == "TF-IDF":
        tfidf_table = calculate_tfidf()
        actor_tag_matrix = transform()
        actor_tag_matrix = actor_tag_matrix.drop(actor_tag_matrix.columns[0],axis=1)
        s = tfidf_similarity()
    elif model == "SVD":
        actor_tag_matrix = generate_actor_tag_matrix()
        actor_tag_matrix = actor_tag_matrix.drop(actor_tag_matrix.columns[0],axis=1)
        s = svd_similarity(num_components=5)
    elif model == "PCA":
        actor_tag_matrix = generate_actor_tag_matrix()
        actor_tag_matrix = actor_tag_matrix.drop(actor_tag_matrix.columns[0], axis=1)
        s = pca_similarity(num_components=5)
    elif model == "LDA":
        actor_tag_matrix = generate_actor_tag_matrix()
        actor_tag_matrix = actor_tag_matrix.drop(actor_tag_matrix.columns[0], axis=1)
        s = lda_similarity(num_components=5)
    df = s.T
    df = df.reset_index()
    df.columns = ['actorid', 'sim_score']
    print(pd.merge(df,imdb_actor_info,left_on='actorid',right_on='id')[['actorid','name','sim_score']])