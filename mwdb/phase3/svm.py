#!/usr/bin/env python3
# -*- coding: utf-8 -*-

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
TRAIN_LABELLED_FILE = sys.argv[1]
# TEST_LABELLED_FILE = sys.argv[2]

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

def label_apply(row,label):
    pdb.set_trace()
    value = 1

def predict(classifiers, X, y):
    predictions = {}
    labels = [k for k in classifiers.keys()]
    for label, s in classifiers.items():
        predictions[label] = s.predict(X)

    votes = np.zeros((X.shape[0], len(labels)))
    yy = []
    for i in range(X.shape[0]):
        for j, label in enumerate(labels):
            if predictions[label][i] == 1:
                votes[i][j] += 1
            else:
                for k in range(len(labels)):
                    if k != j:
                        votes[i][k] += 1
        yy.append(labels[votes[i].argmax()])

    yy_df = pd.DataFrame({'label': yy})
    return yy_df, (yy_df['label'] != y).sum()/X.shape[0]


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
    F = open(TRAIN_LABELLED_FILE, 'r')
    data = list()
    for line in F:
        inp = list(line.strip(' \n').split(','))
        for i in range(len(inp)-1):
            data.append([int(inp[i]),inp[-1]])
    labelled_data = pd.DataFrame(data=data, columns=['movieid','label'])
    labels = labelled_data.label.unique()
    for label in labels:
        y = (labelled_data.label == label).astype(np.int8)
        labelled_data[label] = y + y - 1

    labelled_data_tfidf = pd.merge(labelled_data[['movieid']], df_tfidf, how='inner', on='movieid')
    X_train = labelled_data_tfidf.pivot(index='movieid',columns='tagid',values='tfidf').fillna(0)

    df_movieid = pd.DataFrame({'movieid': X_train.index})
    train_labels = pd.merge(df_movieid, labelled_data, on='movieid').sort_values(['movieid'])

    pca = PCA(n_components=50)
    X = pca.fit_transform(X_train.values)

    classifiers = {}
    for label in labels:
        y = train_labels[label].values
        s = SVM(0.17)
        s.fit(X, y)
        classifiers[label] = s

    predictions, error = predict(classifiers, X, train_labels['label'])
    train_labels['prediction'] = predictions['label']
    print(pd.merge(train_labels, df_mlmovies, on='movieid')[['moviename', 'prediction']].to_string(index=False))
    print('')
    print('Accuracy: {}%'.format(100*(1-error)))

    # F = open(TEST_LABELLED_FILE, 'r')
    # data = list()
    # for line in F:
    #     inp = list(line.strip(' \n').split(','))
    #     for i in range(len(inp)-1):
    #         data.append([int(inp[i]),inp[-1]])
    # labelled_data = pd.DataFrame(data=data, columns=['movieid','label'])
    # labels = labelled_data.label.unique()
    # for label in labels:
    #     y = (labelled_data.label == label).astype(np.int8)
    #     labelled_data[label] = y + y - 1
    #
    # labelled_data_tfidf = pd.merge(labelled_data[['movieid']], df_tfidf, how='inner', on='movieid')
    # X_test = labelled_data_tfidf.pivot(index='movieid',columns='tagid',values='tfidf').fillna(0)
    #
    # df_movieid = pd.DataFrame({'movieid': X_test.index})
    # test_labels = pd.merge(df_movieid, labelled_data, on='movieid').sort_values(['movieid'])
    #
    # X = pca.transform(X_test.values)
    #
    # print('Test error: ', accuracy(classifiers, X, test_labels['label']))


if __name__ == '__main__':
    main()
