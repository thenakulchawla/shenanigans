from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn import metrics
import pandas as pd
import numpy as np
import os
from sklearn.cluster import KMeans

# The dataset is shared with phase1; resolve it from this file so the script works from any directory.
DATASET_ROOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'phase1', 'phase1_dataset')

def find_similarity_group_actors(k,no_groups):
    actor_tf_idf = generate_actor_model()
    #actor_similarity = pd.DataFrame(cosine_similarity(actor_tf_idf), index=actor_tf_idf.index, columns=actor_tf_idf.index)
    actor_similarity = actor_tf_idf.dot(actor_tf_idf.T)
    svd = TruncatedSVD(k)
    actor_similarity_reduced = svd.fit_transform(actor_similarity)
    actor_similarity_reduced = pd.DataFrame(actor_similarity_reduced,index=actor_tf_idf.index)
    print('latent sematics : ')
    for i in range(0,k):
        print(svd.components_[i].tolist())
    #actor_similarity_reduced = normalize(actor_similarity_reduced, norm='l2', axis = 0, copy = True, return_norm = False)
    km = KMeans(copy_x=True, init='k-means++', max_iter=300,
           n_clusters=no_groups, n_init=10,
           random_state=None, tol=0.0001, verbose=0)
    labels = actor_tf_idf.index
    km.fit(actor_similarity_reduced)
    df = pd.DataFrame({
        'id':labels.values.tolist(),
        'groups':km.labels_.tolist()
    })

    actor_info = readcsv('imdb-actor-info.csv')
    df = pd.merge(actor_info,df,on='id')
    print(df.iloc[:,[1,3]].sort_values(['groups','name'], ascending=[True, True]).to_string())


def generate_actor_model():
    df_tags = readcsv('mltags.csv')
    df_genome_tags = readcsv('genome-tags.csv')
    df_tags['timestamp'] = pd.to_datetime(df_tags['timestamp'])
    df_tags_with_min_max = scale_down_ts_to_between_two_one(df_tags,'timestamp','movieid',
                                  'timestamp_min','timestamp_max','ts_rank')
    df_actor = readcsv('movie-actor.csv')
    df_actor_with_min_max = scale_down_to_between_two_one(df_actor,'actor_movie_rank'
                                                          ,'movieid','rank_min','rank_max','actor_rank')

    merged = pd.merge(df_actor_with_min_max.iloc[:,[0,1,2,5]],df_tags_with_min_max.iloc[:,[1,2,6]], on='movieid')
    merged['COUNTER'] = 1
    merged['COUNTER'] = pd.to_numeric(merged['COUNTER'])
    merged['ts_rank'] = pd.to_numeric(merged['ts_rank'])
    merged['actor_rank'] = pd.to_numeric(merged['actor_rank'])
    merged['COUNTER'] = merged.COUNTER * merged.ts_rank * merged.actor_rank
    merged=pd.merge(merged,df_genome_tags, left_on='tagid', right_on='tagId')
    group_data = pd.DataFrame(merged.groupby(['actorid', 'tag'])['COUNTER'].sum())
    term_vector = group_data.pivot_table('COUNTER', ['actorid'], 'tag')
    term_vector.index.names = ['label']
    count_df = generate_idf(term_vector)

    term_vector = term_vector.fillna(0)
    term_vector = generate_TF(term_vector)
    tf_idf = term_vector.copy(deep=True)
    tf_idf = tf_idf.mul(count_df.loc['idf'], axis='columns')
    return tf_idf


def scale_down_to_between_two_one(df, field, group_field, new_min_label
                                  , new_max_label, new_field_label):
    ## useless from here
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
    #     lambda row: ((row[field] - row[new_min_label])
    #                  / (row[new_max_label] - row[new_min_label])
    #                  if row[new_max_label] != row[new_min_label] else 1)
    #                 * (RANGE_MAX - RANGE_MIN) + RANGE_MIN, axis=1)
    #
    ## useless till here, to be removed after refactoring
    df_with_min_max[new_field_label] = df_with_min_max.apply(lambda row: (1/row[field]), axis=1)
    return df_with_min_max

# calculates the movie rank
def scale_down_ts_to_between_two_one(df, field, group_field, new_min_label
                                  , new_max_label, new_field_label):
    ## useless from here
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
    # useless till here, to be removed.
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

def readcsv(name):
    df = pd.read_csv(os.path.join(DATASET_ROOT_PATH, name))
    # phase1's actor file calls the id column 'actorid'; this script expects 'id'
    if name == 'imdb-actor-info.csv':
        df = df.rename(columns={'actorid': 'id'})
    return df

if __name__ == '__main__':
    find_similarity_group_actors(3,3)
