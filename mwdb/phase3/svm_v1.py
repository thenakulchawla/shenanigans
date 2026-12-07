#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Earlier variant of svm.py (was a file named '): reads input2.csv instead of taking the labelled file as an argument.

import numpy as np
import os
import pdb
import sys
import pandas as pd
import math
from sklearn.decomposition import PCA, TruncatedSVD
from numpy.linalg import matrix_rank

# Form SVM with L1 regularization problem.
import cvxpy
from cvxpy import *

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')
MLTAGS_CSV = os.path.join(DATASET_DIR, 'mltags.csv')
MLMOVIES_CSV = os.path.join(DATASET_DIR, 'mlmovies.csv')
MLRATINGS_CSV = os.path.join(DATASET_DIR, 'mlratings.csv')
GENOME_TAGS_CSV = os.path.join(DATASET_DIR, 'genome-tags.csv')
LABELLED_FILE = 'input2.csv'

decay_function = lambda x: 1.5 - 1./(1+x)

class SVM:
    def __init__(self, C=1.0):
        self._weights = None
        self._bias = None
        self._lmbda_val = C

    def fit(self, X, y):
        self._weights = Variable(X.shape[1])
        self._bias = Variable()
        self._lmbda = Parameter(nonneg=True)
        self._lmbda.value = self._lmbda_val
        f = cvxpy.sum(pos(1 - multiply(y, X @ self._weights - self._bias)))
        p = Problem(Minimize(f/X.shape[0] + self._lmbda*norm(self._weights)))
        p.solve()

    def predict(self, X):
        if not isinstance(X, np.ndarray):
            X = np.array(X)
        return np.sign(X.dot(self._weights.value) - self._bias.value)

def load_csv(path,colList):
    df_to_return =  pd.read_csv(path,usecols=colList)
    return df_to_return

def join_df(left,right,join_type,key1,key2):
    joined_df = pd.merge(left,right,how=join_type,on=[key1,key2])
    return joined_df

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

def main():
    # ## Test SVM
    # # Example code copied from http://scikit-learn.org/stable/modules/generated/sklearn.svm.SVC.html
    # X = np.array([[-1, -1], [-2, -1], [1, 1], [2, 1]])
    # y = np.array([1, 1, 2, 2])
    # clf = SVM()
    # clf.fit(X, y)
    # # Expected answer 1.
    # print(clf.predict([[-0.8, -1]]))

    df_mlmovies = pd.read_csv(MLMOVIES_CSV)
    df_mlmovies = df_mlmovies.drop(['genres'],axis=1)
    df_mltags = pd.read_csv(MLTAGS_CSV)
    df_tfidf = TF_IDF(df_mlmovies,df_mltags)
    df_tfidf_pivot = df_tfidf.pivot_table('tfidf',['movieid'],'tagid').fillna(0)
    F = open(LABELLED_FILE,'r')
    data = list()
    for line in F:
        inp = list(line.strip(' \n').split(','))
        for i in range(len(inp)-1):
            data.append([int(inp[i]),inp[-1]])
    labelled_data = pd.DataFrame(data=data,columns=['movieid','label'])
    # pdb.set_trace()

    u, s, v = np.linalg.svd(df_tfidf_pivot.values, full_matrices=True)

    # Keep the components with singular value > 1 (s is sorted descending). Bounded, since every value
    # can be > 1; PCA allows at most min(n_samples, n_features).
    no_of_components = int(np.min([(s > 1).sum(), *df_tfidf_pivot.shape]))  # not min(): `from cvxpy import *` shadows it

    pca = PCA(n_components=no_of_components)
    # pca.fit(df_tfidf_pivot)
    pca_transformed_data = pca.fit_transform(df_tfidf_pivot.values)

    # pdb.set_trace()


if __name__ == '__main__':
    main()


    

