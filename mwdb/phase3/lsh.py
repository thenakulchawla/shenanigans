import numpy as np
import pandas as pd
from sklearn.decomposition import PCA, TruncatedSVD, LatentDirichletAllocation
from sklearn import manifold
import os

# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')
NUM_LAYERS = 10
NUMBER_OF_HASHES = 7
DIMENSIONS = 500
DATA_PATH = DATASET_DIR
df_movies = pd.read_csv(os.path.join(DATASET_DIR, 'mlmovies.csv'))

def get_movies_in_tag_space():
    print("Generating movie tf-idf")
    df_tags = pd.read_csv(os.path.join(DATA_PATH,'mltags.csv'))
    df_genome_tags = pd.read_csv(os.path.join(DATA_PATH,'genome-tags.csv'))
    df_tags['timestamp'] = pd.to_datetime(df_tags['timestamp'], format='%Y/%m/%d %H:%M:%S')
    df_tags_with_min_max = scale_down_ts_to_between_two_one(df_tags, 'timestamp', 'movieid',
                                                            'timestamp_min', 'timestamp_max', 'ts_rank')

    merged = pd.merge(df_movies, df_tags_with_min_max.iloc[:, [1, 2, 6]],
                      on='movieid')
    merged['COUNTER'] = 1
    merged['COUNTER'] = pd.to_numeric(merged['COUNTER'])
    merged['ts_rank'] = pd.to_numeric(merged['ts_rank'])
    merged['COUNTER'] = merged.COUNTER * merged.ts_rank
    merged = pd.merge(merged, df_genome_tags, left_on='tagid', right_on='tagId')
    group_data = pd.DataFrame(merged.groupby(['movieid', 'tag'])['COUNTER'].sum())
    term_vector = group_data.pivot_table('COUNTER', ['movieid'], 'tag')
    term_vector.index.names = ['label']
    count_df = generate_idf(term_vector)

    term_vector = term_vector.fillna(0)
    term_vector = generate_TF(term_vector)
    tf_idf = term_vector.copy(deep=True)
    tf_idf = tf_idf.mul(count_df.loc['idf'], axis='columns')
    tf_idf.iloc[:,0].to_csv(os.path.join(DATA_PATH,'movie-tf-idf.csv'))
    return tf_idf

def scale_down_ts_to_between_two_one(df, field, group_field, new_min_label
                                  , new_max_label, new_field_label):
    min_df = df[field].groupby(df[group_field]).min()
    min_df = min_df.to_frame()
    min_df = min_df.reset_index(level=[group_field])
    max_df = df[field].groupby(df[group_field]).max()
    max_df = max_df.to_frame()
    max_df = max_df.reset_index(level=[group_field])
    min_df.columns = [group_field, new_min_label]
    max_df.columns = [group_field, new_max_label]
    min_max_df = pd.merge(min_df, max_df, on=group_field)
    df_with_min_max = pd.merge(df, min_max_df, on=group_field)
    # df_with_min_max[new_field_label] = df_with_min_max.apply(
    #     lambda row: ((row[field].timestamp() - row[new_min_label].timestamp())
    #                  / (row[new_max_label].timestamp() - row[new_min_label].timestamp())
    #                  if row[new_max_label].timestamp() != row[new_min_label].timestamp() else 1)
    #                 * (RANGE_MAX - RANGE_MIN) + RANGE_MIN, axis=1)

    df_with_min_max[new_field_label] = df_with_min_max.apply(lambda row: (1-(1/(1+row[field].timestamp()))), axis=1)
    return df_with_min_max

def generate_TF(term_vector):
    term_vector['total_freq'] = term_vector.sum(axis=1)
    columns = term_vector.columns.tolist()
    columns.remove('total_freq')
    term_vector = term_vector[columns].div(term_vector.total_freq, axis=0)
    return term_vector

## given a term vector it generates Inverse Document frequency for all the documents
## in the dataframe
def generate_idf(term_vector):
    count = term_vector.count(axis='index')
    count_df = count.to_frame()
    count_df['total_docs'] = len(term_vector.index)
    count_df.columns = ['tag_count', 'total_docs']
    count_df['total_docs'] = pd.to_numeric(count_df['total_docs'])
    count_df['tag_count'] = pd.to_numeric(count_df['tag_count'])
    count_df['idf'] = np.log(count_df.total_docs / count_df.tag_count)
    count_df = count_df.T
    return count_df

def generate_planes(number_of_hashes,dim):
    return np.random.normal(size=[number_of_hashes,dim])

def generate_multiple_layers(num_layer,number_of_hashes,dim):
    layers = [generate_planes(number_of_hashes,dim)
                           for _ in range(0,num_layer)]
    return layers

def intialise_index_structure(number_of_indexes):
    indexes = [{} for i in range(0,number_of_indexes)]
    return indexes

def hash(point, planes):
    #print(len(planes),'----',len(point))
    projections = np.dot(planes,point)
    return ''.join(['1' if val>0 else '0' for val in projections])

def create_index(planes, data_frame):
    index_data = {}
    for index, row in data_frame.iterrows():
        h = hash(row.to_numpy(),planes)
        if h in index_data:
            val = index_data[h];
            val.append(index)
            index_data[h] = val
        else:
            index_data[h] = [index]
    return index_data

def main(argv):
    NUM_LAYERS = int(argv[1])
    NUMBER_OF_HASHES = int(argv[2])
    DIMENSIONS = int(argv[3])
    planes = generate_multiple_layers(NUM_LAYERS, NUMBER_OF_HASHES, DIMENSIONS)

    tf_idf = get_movies_in_tag_space()
    svd = TruncatedSVD(n_components=DIMENSIONS)
    df = svd.fit_transform(tf_idf)
    # seed = np.random.RandomState(seed=3)
    # mds = manifold.MDS(n_components=DIMENSIONS, max_iter=3000, eps=1e-9, random_state=seed,
    #                    dissimilarity="euclidean", n_jobs=1)
    # df = mds.fit_transform(tf_idf)
    df = pd.DataFrame(df, index=tf_idf.index)
    #print(df)
    #intialise_index_structure(NUM_LAYERS)
    #df = pd.DataFrame(np.random.normal(size=[1000,DIMENSIONS]))
    irrelavant_candidates = set([])
    index_list = list()
    for plane in planes:
        index_list.append(create_index(plane,df))
    query_point = None
    while(True):
        print('Menu:')
        print('1.query point')
        print('2.feedback')
        print('3.exit')
        choice = input('enter your input\n')
        choice = choice.strip()
        if choice == '1':
            q_point = int(input('enter the query point\n').strip())
            try:
                query_point = df.loc[[q_point]]
            except KeyError:
                print("query point doesn't exist")
                continue
            number_of_neighbours = int(input('enter number of neighbours\n').strip())
            irrelavant_candidates = set([q_point])
    #query_point = np.random.normal(size=[1,DIMENSIONS])
    #print(query_point[0])
    #number_of_neighbours = 10

        elif choice == '2':
            feedback= input('enter feedback\n').strip()
            feedback = feedback.split()

            if len(points) > 0:
                res = points.iloc[:,0].to_numpy()
                relavant_candidates = set([])
                feed_back_irrelavant_candidates = set([])
                for i in range(0,len(res)):
                    if feedback[i] == 'i':
                        feed_back_irrelavant_candidates.add(res[i])
                    elif feedback[i] == 'r':
                        relavant_candidates.add(res[i])
                    else:
                        continue
                #print(relavant_candidates)
                #print(feed_back_irrelavant_candidates)
                distance = None
                for index in relavant_candidates:
                    point = df.loc[[index]].to_numpy()[0]
                    if distance is not None:
                        distance = distance + (point - query_point)
                    else:
                        distance = point - query_point
                for index in feed_back_irrelavant_candidates:
                    point = df.loc[[index]].to_numpy()[0]
                    if distance is not None:
                        distance = distance + (query_point - point)
                    else:
                        distance = query_point - point
                distance = distance/(len(relavant_candidates)+len(feed_back_irrelavant_candidates))
                query_point = query_point+distance
                irrelavant_candidates = irrelavant_candidates.union(feed_back_irrelavant_candidates)
        elif choice == '3':
            break
        else:
            continue
        candidates = query(query_point.to_numpy()[0],planes,index_list,number_of_neighbours,irrelavant_candidates)
        points = get_top_k_points(candidates,df,query_point.to_numpy()[0],number_of_neighbours)
        points = pd.merge(points,df_movies, on='movieid')
        print(points.iloc[:,[0,1,2]])

import operator
def get_top_k_points(candidates,df,query_point,k):
    neighbours= {}
    for l in candidates:
        row = df.loc[[l]]
        distance = np.sqrt(np.sum((row.to_numpy()-query_point)**2))
        #print(distance)
        neighbours[l] = distance
    sorted_x = sorted(neighbours.items(), key=operator.itemgetter(1))
    points_df = pd.DataFrame(sorted_x[0:k])
    points_df.columns = ['movieid','distance']
    return points_df

def query(query_point,planes,index_list,number_of_neighbours,irrelavant_candidates):
    #print('irrelavant candidates : ',irrelavant_candidates)
    visted_buckets = set([])
    candidates = set([])
    number_of_movies = []
    for i in range(0,len(planes)):
        h = hash(query_point, planes[i])
        index_for_plane= index_list[i];
        if h in index_for_plane:
            candidates = candidates.union(index_for_plane[h])
            try:
                number_of_movies.append(index_for_plane[h])
            except KeyError:
                pass
            visted_buckets.add(h)
    candidates = candidates.difference(irrelavant_candidates)
    count = 1
    while len(candidates)<number_of_neighbours:
        is_all_buckets_visited = True
        for i in range(0, len(planes)):
            h = hash(query_point, planes[i])
            if len(h) == count:
                is_all_buckets_visited = False
                break
            h=h[:-count]
            index_for_plane = index_list[i];
            for key, value in index_for_plane.items():
                if key.startswith(h) and key not in visted_buckets:
                    candidates = candidates.union(value)
                    try:
                        number_of_movies.append(value)
                    except KeyError:
                        pass
                    visted_buckets.add(key)
        candidates = candidates.difference(irrelavant_candidates)
        count = count+1
        if not is_all_buckets_visited:
            print('all buckets visited')
            break
    flat_list = [item for sublist in number_of_movies for item in sublist]
    print('total:' ,len(flat_list))
    print("unique : ",len(candidates))
    return candidates

import sys
if __name__ == '__main__':
    main(sys.argv)