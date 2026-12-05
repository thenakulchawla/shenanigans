import pandas as pd
import sys
import math
import os

from dateutil import parser

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase1_dataset')

def dataset_path(name):
    return os.path.join(DATASET_DIR, name)

def decay_function(x):
    return 1-(1./(1+x))

def read_mltags():
    df = pd.read_csv(dataset_path('mltags.csv'))
    ts = df['timestamp'].map(lambda x: parser.parse(x))
    minTs = ts.min()
    maxD = ts.max()-minTs
    tss = ts.map(lambda x: decay_function(2*(x-minTs)/maxD))
    df['timestamp_weight'] = tss
    return df

def read_mlmovies():
    df = pd.read_csv(dataset_path('mlmovies.csv'))

    # Source: https://stackoverflow.com/questions/17116814/pandas-how-do-i-split-text-in-a-column-into-multiple-rows
    genre_series = df['genres'].str.split('|', expand=True).stack()
    genre_series.index = genre_series.index.droplevel(-1)
    genre_series.name = 'genre'
    return df.join(genre_series)
