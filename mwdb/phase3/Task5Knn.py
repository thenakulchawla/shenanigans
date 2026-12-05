import pandas as pd
from sklearn.decomposition import TruncatedSVD
import numpy as np
import os
import task1a

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')

NUM_LAYERS = 10
NUMBER_OF_HASHES = 7
DIMENSIONS = 400
DATA_PATH = DATASET_DIR
df_movies = pd.read_csv(os.path.join(DATASET_DIR, 'mlmovies.csv'))
import lsh
from operator import itemgetter


def find_response(neighbors, classes, labelled_data):
    no_samples = [0] * len(classes)

    for n in neighbors:
        for ctr, c in enumerate(classes):
            if labelled_data.loc[labelled_data['movieid'] == n, 'label'].values[0] == c:
                no_samples[ctr] += 1

    return max(enumerate(no_samples), key=itemgetter(1))


#def get_classes(training_set):
    #return training_set['genres'].tolist()


def main(argv):

    NUM_LAYERS = int(argv[1])
    NUMBER_OF_HASHES = int(argv[2])
    DIMENSIONS = int(argv[3])
    LABELLED_FILE = argv[4]
    planes = lsh.generate_multiple_layers(NUM_LAYERS, NUMBER_OF_HASHES, DIMENSIONS)
    df_mlmovies = pd.read_csv(os.path.join(DATASET_DIR, 'mlmovies.csv'))
    df_mltags = pd.read_csv(os.path.join(DATASET_DIR, 'mltags.csv'))
    F = open(LABELLED_FILE, 'r')
    data = list()
    for line in F:
        inp = list(line.strip(' \n').split(','))
        for i in range(len(inp) - 1):
            data.append([int(inp[i]), inp[-1]])
    labelled_data = pd.DataFrame(data=data, columns=['movieid', 'label'])
    labels = labelled_data.label.unique()
    for label in labels:
        y = (labelled_data.label == label).astype(np.int8)
        labelled_data[label] = y + y - 1

    #labelled_data = pd.read_csv(path)
    #x = labelled_data[:500]
    labelled_movies = labelled_data['movieid'].tolist()
    all_data = task1a.TF_IDF(df_mlmovies, df_mltags)
    #all_data = pd.read_csv(os.path.join(DATASET_DIR, 'mltags.csv'))
    test_movies = all_data[~all_data.movieid.isin(labelled_movies)]['movieid'].unique().tolist()
    tf_idf = lsh.get_movies_in_tag_space()

    svd = TruncatedSVD(n_components=DIMENSIONS)
    df = svd.fit_transform(tf_idf)  # Training data
    df = pd.DataFrame(df, index=tf_idf.index)
    irrelavant_candidates = set([])
    index_list = list()
    labelled_movies_df = df[df.index.isin(labelled_movies)]
    for plane in planes:
        index_list.append(lsh.create_index(plane, labelled_movies_df))
    query_point = None
    number_of_neighbours = int(input('enter number of neighbours\n').strip())

    classes = labels
    for query_point in test_movies:
        try:
            query_point_df = df.loc[[query_point]]
        except KeyError:
            print("query point doesn't exist")
            continue
        candidates = lsh.query(query_point_df.to_numpy()[0], planes, index_list, number_of_neighbours,
                                irrelavant_candidates)
        points = lsh.get_top_k_points(candidates, labelled_movies_df, query_point_df.to_numpy()[0],
                                       number_of_neighbours)
        points = pd.merge(points, df_movies, on='movieid')
        neighbors = points['movieid'].tolist()
        # get the class with maximum number of samples
        index, value = find_response(neighbors, classes, labelled_data)

        print(df_mlmovies.loc[df_mlmovies['movieid'] == query_point, 'moviename'].iloc[0] +':', classes[index])


import sys

if __name__ == '__main__':
    main(sys.argv)