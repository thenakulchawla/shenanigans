# Variant of Task5DecisionTree.py (was code/Task5DecisionTree.py): always reads phase3_dataset/input.csv instead of taking the file as an argument.
import pandas as pd
import numpy as np
import math
import sys
import random
import os
from sklearn.decomposition import TruncatedSVD

#Hyper Parameters
MAX_DEPTH_EACH_TREE = 100
MIN_SIZE_EACH_LEAFNODE = 3
RANDOM_FOREST_TOTAL_TREES = 3
TAGS_EACH_TREE = 20
MIN_MAX_TAG_VALUE = 0.000000000000000001
TRAINING_SAMPLES = 100
PREDICT_MOVIE = 7202
MIN_SPLIT_SIZE = 2
NO_OF_COMPONENTS = 30
# The dataset lives next to this file, so scripts work from any directory (including `bazel run`).
DATASET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'phase3_dataset')
LABELLED_FILE = os.path.join(DATASET_DIR, 'input.csv')
ML_TAGS = os.path.join(DATASET_DIR, 'mltags.csv')

def load_csv(path,colList):
    df_to_return =  pd.read_csv(path,usecols=colList)
    return df_to_return

def join_df(left,right,join_type,key1,key2):
    joined_df = pd.merge(left,right,how=join_type,on=[key1,key2])
    return joined_df

def information_gain(given_movies,splitting_tag,valueforsplit):  #It is assumed that dataset passed here has already been filtered.
    starting_entropy = calEntropy(given_movies)
    first_split = given_movies.loc[given_movies[splitting_tag]<valueforsplit]
    second_split = given_movies.loc[given_movies[splitting_tag]>=valueforsplit]
    split_count = [float(len(first_split.index)),float(len(second_split.index))]
    total_movies = float(sum(split_count))
    first_entropy = calEntropy(first_split)
    second_entropy = calEntropy(second_split)
    try:
        split_info = -((split_count[0]/total_movies)*math.log((split_count[0]/total_movies),2) + (split_count[0]/total_movies)*math.log((split_count[0]/total_movies),2))
    except:
        return float('-inf'), [first_split, second_split]
    entropy_end = ((split_count[0]/total_movies)*first_entropy) + ((split_count[1]/total_movies)*second_entropy)
    info_gain = starting_entropy - entropy_end
    return float(info_gain/split_info),[first_split,second_split]

def calEntropy(given_movies):
    unique_labels = given_movies.label.unique()
    total_movies = len(given_movies.index)
    entropy = 0
    for label in unique_labels:
        movies = len(given_movies.loc[given_movies['label']==label].index)
        fraction = float(float(movies)/float(total_movies))
        if fraction!=0:
            entropy -= fraction * math.log(fraction,2)
    return entropy

class Leafnode:
    def __init__(self,dataset):
        self.label = dataset['label'].mode()[0]
        total_entries = len(dataset.index)
        self.confidenceScore = float(float(dataset.loc[dataset.label==self.label]['movieid'].count())/float(total_entries))
        # print('Label',self.label,'Confidence Score',self.confidenceScore)
    def isLeaf(self):
        return True

class Node:
    def __init__(self,groups,splitting_tag,splitting_value):
        self.left = groups[0]
        self.right = groups[1]
        self.splitting_tag = splitting_tag
        self.splitting_value = splitting_value
    def isLeaf(self):
        return False

def best_split(dataset):
    max_gain,split_tag,spliting_value = float('-inf'),999,999
    tags = list(dataset.columns[:-2])
    # print('tags',tags)
    final_group = None
    random.shuffle(tags)
    for tag in tags:
        maxi = dataset[tag].max()
        # print('maxi',maxi)
        if maxi>MIN_MAX_TAG_VALUE:
            i = maxi/4
        else:
            continue
        while i<maxi:
            # print('Dataset being used for info_check',dataset,'Tag',tag)
            gain,groups = information_gain(dataset,tag,i)
            if len(groups[0])<MIN_SPLIT_SIZE or len(groups[1])<MIN_SPLIT_SIZE:
                i += maxi/4
                continue
            # print('Gain for',tag,'value',i,'is:',gain)
            if gain>max_gain:
                max_gain = gain
                split_tag = tag
                spliting_value = i
                final_group = groups
                # print(max_gain,split_tag,spliting_value)
            i += maxi/4
    if final_group==None:
        return Leafnode(dataset)
    return Node(final_group,split_tag,spliting_value)#{'tag':split_tag,'splitting_val':spliting_value,'groups':final_group}

def split(node,min_size,max_depth,current_depth):
    left,right = node.left,node.right
    node.left = None
    node.right = None
    if len(left.index)==0 or len(right.index)==0:
        node.left = node.right = Leafnode(pd.concat([left, right]))
        return
    if current_depth >= max_depth:
        node.left, node.right = Leafnode(left), Leafnode(right)
        return
    if len(left) <= min_size:
        node.left = Leafnode(left)
    else:
        node.left = best_split(left)
        if node.left.isLeaf() == False:
            split(node.left, min_size, max_depth, current_depth + 1)
    if len(right) <= min_size:
        node.right = Leafnode(right)
    else:
        node.right = best_split(right)
        if node.right.isLeaf() == False:
            split(node.right, min_size, max_depth, current_depth + 1)

def create_one_tree(dataset, max_depth, min_size):
    root = best_split(dataset)
    split(root, min_size, max_depth, 1)
    return root

def show_tree(node,depth=0):
    if node.isLeaf():
        print('Leaf with label',node.label,'Depth',depth)
    else:
        print('Depth',depth,'Splitting tag',node.splitting_tag,'Splitting_Value',node.splitting_value)
        print('Now Going for Left tree')
        show_tree(node.left,depth+1)
        print('Now Going for Right tree')
        show_tree(node.right,depth+1)

def predict(movie,node,depth=0):
    # print('Splitting Tag',str(node.splitting_tag),'Splitting value',str(node.splitting_value))
    if movie[node.splitting_tag][0]<node.splitting_value:
        if node.left.isLeaf():
            # print('Going Left',node.left.label)
            return node.left.label,node.left.confidenceScore
        else:
            return predict(movie,node.left)
    else:
        if node.right.isLeaf():
            # print('Going Right',node.right.label)
            return node.right.label,node.right.confidenceScore
        else:
            return predict(movie,node.right)

def create_random_forest(dataset):
    print("Starting Creation of Random Forest")
    tags = sorted(list(dataset.columns))[:-2]
    # print(tags)
    forest = list()
    #creating 10 random forest trees
    for i in range(RANDOM_FOREST_TOTAL_TREES):
        random.shuffle(tags)
        tags_to_use = tags[:min(TAGS_EACH_TREE,(len(dataset.columns)-2))]
        # print('Creating one more tree using tags',tags_to_use)
        forest.append(create_one_tree(dataset.loc[:,tags_to_use+['label','movieid']],min_size=MIN_SIZE_EACH_LEAFNODE,max_depth=MAX_DEPTH_EACH_TREE))
        # show_tree(forest[-1])
        print("Tree Number "+str(i+1) + " created.")
    return forest

def predict_from_forest(movie,forest):
    predictions = dict()
    i = 0
    for tree in forest:
        label,confidence = predict(movie,tree)
        # print(label,confidence)
        if label in predictions:
            predictions[label] += confidence
        else:
            predictions[label] = confidence
        # print('Label from tree',tree,label)
        # print('From tree',i,'label',label)
        i += 1
    v = list(predictions.values())
    k = list(predictions.keys())
    return k[v.index(max(v))],max(v)



def run_classifier():
    # LABELLED_FILE = '..\\Phase3_dataset\\' + sys.argv[1]
    mltags_df = load_csv(ML_TAGS,['userid','movieid','tagid'])
    movies_tags_df = pd.DataFrame({'total_tags':mltags_df.groupby(['movieid','tagid'])['userid'].count()}).reset_index()
    movies_tags_df = pd.pivot_table(movies_tags_df,values='total_tags',index=['movieid'],columns = ['tagid']).fillna(0)
    norm_columns = movies_tags_df.apply(lambda x: x / x.sum(), axis=1)
    # print(norm_columns)
    # u, s, v = np.linalg.svd(norm_columns.values, full_matrices=True)
    # u = None
    # v = None
    # i = 0
    # val = s[i]
    # while val > 0.9:
    #     i += 1
    #     val = s[i]
    # s = None
    no_of_components = NO_OF_COMPONENTS
    svd = TruncatedSVD(n_components=no_of_components)
    LSAmatrix = svd.fit_transform(norm_columns)
    norm_columns = pd.DataFrame(data=LSAmatrix,index=movies_tags_df.index)
    norm_columns.reset_index(level=['movieid'],inplace=True)
    norm_columns.columns = norm_columns.columns.astype(str)
    # print(norm_columns)
    F = open(LABELLED_FILE,'r')
    data = list()
    for line in F:
        inp = list(line.strip(' \n').split(','))
        for i in range(len(inp)-1):
            data.append([int(inp[i]),inp[-1]])
    labelled_data = pd.DataFrame(data=data,columns=['movieid','label'])
    # # for tag in tags:
    # #     if norm_columns[tag].max() < MIN_MAX_TAG_VALUE:
    # #         norm_columns.drop([tag], axis=1,inplace = True)
    # norm_columns.drop(['index'],axis=1,inplace=True)
    # print(labelled_data)
    training_movies = list(labelled_data.movieid.unique())
    training_norm_columns = join_df(norm_columns,labelled_data,'inner','movieid','movieid')
    # print(training_norm_columns)
    forest = create_random_forest(training_norm_columns)
    predicted_labels = dict()
    print("Creating Predictions Now")
    for movie in norm_columns.movieid.unique():
        if movie not in training_movies:
            label,confidence = predict_from_forest(norm_columns.loc[norm_columns['movieid']==movie,:].reset_index(),forest)
            if label in predicted_labels:
                predicted_labels[label].append((movie,confidence))
            else:
                predicted_labels[label] = list()
                predicted_labels[label].append((movie, confidence))


    print('Output:')
    print('(Label_Predicted:[movieids predicted])')
    for label in predicted_labels:
        print(label,[int(element[0]) for element in sorted(predicted_labels[label], key= lambda predicted_label : predicted_label[1],reverse=True)])

pd.set_option('display.max_columns', 500)
pd.set_option('display.width', 1000)
pd.set_option('display.max_rows', 500)
pd.options.mode.chained_assignment = None
if __name__ == '__main__':
    run_classifier()
