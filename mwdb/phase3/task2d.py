import pandas as pd
import math
from sklearn.decomposition import PCA, TruncatedSVD, LatentDirichletAllocation
from numpy.linalg import matrix_rank
 

# These binarize `table`'s numeric columns in place; callers rely on `table` itself changing.
# (They used to write through table._get_numeric_data(), which is a copy under pandas 3's copy-on-write.)
def latent_tag_count(table):
    cols = table.select_dtypes('number').columns
    num = table[cols]
    table[cols] = num.mask(num < 0, 0).mask(num > 0, 1)
    #means = table.mean(axis=0)
    #table[(table > 0) & (table < means)] = 1
    #table[(table >= means)] = 2
    #table[(table <= 0)] = 0
    return  table

def latent_tag_count_lda(table):
    cols = table.select_dtypes('number').columns
    num = table[cols]
    table[cols] = num.mask(num < 0.5, 0).mask(num >= 0.5, 1)
    return table

def ask_user_input():
    #pdb.set_trace()
    relevant_movies = str(input("State relevant movies space separated ONLY"))
    non_relevant_movies = str(input("State non relevant movies space separated ONLY"))
    if relevant_movies == "":
        relevant_movies = []
    else:
        relevant_movies = relevant_movies.split()
    if non_relevant_movies == "":
        non_relevant_movies = []
    else :
        non_relevant_movies = non_relevant_movies.split()
    return relevant_movies, non_relevant_movies

# r = count of tag in relevant documents
# R = total number of relevant items
# n = count of tags in the entire document
def find_updated_list(user_movies,doc_term_space,non_relevant_movies, relevant_movies, df, model):
    #pdb.set_trace()
    relevant_movies = df[df.movieid.isin(relevant_movies)]['movieid'].tolist()
    if (model == "PPR"):
        tag_space = generate_movie_tag_matrix(doc_term_space)
        relevant_df = tag_space.T.loc[:, tag_space.T.columns.isin(relevant_movies)]
        query_vector = generate_query(tag_space, relevant_df)
        sim_calculate = tag_space.dot(query_vector)
    elif (model == "SVD"):
        tag_latent_space = generate_movie_tag_latent_SVD_matrix(doc_term_space)
        relevant_df = tag_latent_space.T.loc[:, tag_latent_space.T.columns.isin(relevant_movies)]
        query_vector = generate_query(latent_tag_count(tag_latent_space), latent_tag_count(relevant_df))
        sim_calculate = tag_latent_space.dot(query_vector)
    elif (model == "PCA"):
        tag_latent_space = generate_movie_tag_latent_PCA_matrix(doc_term_space)
        relevant_df = tag_latent_space.T.loc[:, tag_latent_space.T.columns.isin(relevant_movies)]
        query_vector = generate_query(latent_tag_count(tag_latent_space), latent_tag_count(relevant_df))
        sim_calculate = tag_latent_space.dot(query_vector)
    elif model == "LDA":
        tag_latent_space = doc_term_space
        relevant_df = tag_latent_space.T.loc[:, tag_latent_space.T.columns.isin(relevant_movies)]
        query_vector = generate_query(latent_tag_count_lda(tag_latent_space), latent_tag_count_lda(relevant_df))
        sim_calculate = tag_latent_space.dot(query_vector)
    elif (model == "tensor"):
        tag_latent_space = generate_movie_tag_latent_SVD_matrix(doc_term_space)
        relevant_df = tag_latent_space.T.loc[:, tag_latent_space.T.columns.isin(relevant_movies)]
        query_vector = generate_query(latent_tag_count(tag_latent_space), latent_tag_count(relevant_df))
        sim_calculate = tag_latent_space.dot(query_vector)

    sim_calculate = sim_calculate[~sim_calculate.index.isin(non_relevant_movies)]
    sim_calculate = sim_calculate[~sim_calculate.index.isin(user_movies)]
    sim_calculate = sim_calculate.to_frame()
    sim_calculate.reset_index(level=0,inplace=True)
    return sim_calculate

def generate_movie_tag_latent_SVD_matrix(table):
    temp_pivot = table.pivot(index='movieid', columns='tagid', values='tfidf')
    temp_pivot.fillna(0, inplace=True)
    svd = TruncatedSVD(n_components=matrix_rank(temp_pivot, 0))
    df = svd.fit_transform(temp_pivot)
    df = pd.DataFrame(df, index=temp_pivot.index)
    return df

def generate_movie_tag_latent_PCA_matrix(table):
    temp_pivot = table.pivot(index='movieid', columns='tagid', values='tfidf')
    temp_pivot.fillna(0, inplace=True)
    pca = PCA(n_components=matrix_rank(temp_pivot, 0))
    df = pca.fit_transform(temp_pivot)
    df = pd.DataFrame(df, index=temp_pivot.index)
    return df

def generate_movie_tag_latent_LDA_matrix(table):
    temp_pivot = table.pivot(index='movieid', columns='tagid', values='tfidf')
    temp_pivot.fillna(0, inplace=True)
    lda = LatentDirichletAllocation(n_components = matrix_rank(temp_pivot,0))
    df = lda.fit_transform(temp_pivot)
    df = pd.DataFrame(df, index = temp_pivot.index)
    return df

def generate_movie_tag_matrix(table):
    temp_pivot = table.pivot(index='movieid', columns='tagid', values='tfidf')
    temp_pivot.fillna(0, inplace=True)
    means = temp_pivot.mean(axis=0)
    for col in temp_pivot.columns:
        temp_pivot.loc[temp_pivot[col] < means[col], col] = 0
        temp_pivot.loc[temp_pivot[col] != 0, col] = 1
    return temp_pivot

def generate_query(df1,df2):
    #pdb.set_trace()
    query = pd.Series(0.0, index=df1.columns)
    N = len(df1)
    R = len(df2.columns)
    df2 = df2.T
    for i in df1.columns:
        r = df2[i].sum()
        n = df1[i].sum()

        if (r == R) or (r == 0) or (R == 0) or (n == r):
            query[i] = math.log(((r+(n/N))/(R+1))/((n-r+(n/N))/(N-R+1)))
#            query[i] = math.log(((r+0.5)/(R-r+0.5))/((n-r+0.5)/(N-R-n+r+0.5))) 
        else:
            query[i] = math.log((r/(R-r))/((n-r)/(N-R-n+r)))
    return query
