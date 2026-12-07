#!/usr/bin/env python3
"""Generate a synthetic phase3_dataset/ for the phase3 scripts.

The original course dataset is not in the repo. This builds one with the same schema:

  mlmovies.csv     movieid,moviename,year,genres        (labelled_movies.csv + phase1's movies: real titles/years/genres;
                                                          plus placeholder rows for input2.csv ids found in neither)
  genome-tags.csv  tagId,tag                             (copied from phase1's dataset)
  mltags.csv       userid,movieid,tagid,timestamp        (timestamp as %Y/%m/%d %H:%M:%S, which lsh.py parses)
  mlratings.csv    movieid,userid,imdbid,rating,timestamp (timestamp as %Y-%m-%d %H:%M:%S, which task1d/e parse)
  mlusers.csv      userid
  input.csv        "id ,id ,...,Label" lines              (default training file for Task5DecisionTree)

Tags and ratings are random but genre-driven: each genre has a pool of tags that its movies mostly get
tagged with, and each user has favourite genres they rate higher, so the classifiers and recommenders
have real signal to find. Seeded, so reruns produce identical files.

  python3 mwdb/phase3/generate_dataset.py          # or: bazel run //mwdb/phase3:generate_dataset
"""

import csv
import os
import random
import re
from datetime import datetime, timedelta

SEED = 531
NUM_TAGGERS = 200
NUM_USERS = 1000
TAG_POOL_SIZE = 25
TRAIN_MOVIES_PER_GENRE = 10
TRAIN_GENRE_MIN_MOVIES = 100

HERE = os.path.dirname(os.path.abspath(__file__))
# Under `bazel run`, write into the source tree, not the runfiles tree.
SRC_DIR = os.path.join(os.environ['BUILD_WORKSPACE_DIRECTORY'], 'mwdb', 'phase3') \
    if 'BUILD_WORKSPACE_DIRECTORY' in os.environ else HERE
OUT_DIR = os.path.join(SRC_DIR, 'phase3_dataset')
PHASE1_DIR = os.path.join(SRC_DIR, '..', 'phase1', 'phase1_dataset')
GENOME_TAGS_SRC = os.path.join(PHASE1_DIR, 'genome-tags.csv')
PHASE1_MOVIES_SRC = os.path.join(PHASE1_DIR, 'mlmovies.csv')
MOVIES_SRC = os.path.join(SRC_DIR, 'labelled_movies.csv')
INPUT2_SRC = os.path.join(SRC_DIR, 'input2.csv')


def random_time(rng, start, end):
    return start + timedelta(seconds=rng.randrange(int((end - start).total_seconds())))


def write_csv(name, header, rows):
    with open(os.path.join(OUT_DIR, name), 'w', newline='') as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        w.writerows(rows)
    print('wrote {} ({} rows)'.format(name, len(rows)))


def main():
    rng = random.Random(SEED)
    os.makedirs(OUT_DIR, exist_ok=True)

    with open(MOVIES_SRC, newline='') as f:
        movies = [(int(r['movieid']), r['moviename'], int(r['year']), r['genres']) for r in csv.DictReader(f)]
    known = {m[0] for m in movies}
    # phase1 names carry the year ("Antitrust (2001)") and may have several genres; keep the first.
    with open(PHASE1_MOVIES_SRC, newline='') as f:
        for r in csv.DictReader(f):
            match = re.match(r'^(.*?)\s*\((\d{4})\)\s*$', r['moviename'])
            if int(r['movieid']) not in known and match:
                movies.append((int(r['movieid']), match.group(1), int(match.group(2)), r['genres'].split('|')[0]))
                known.add(int(r['movieid']))
    # input2.csv was made against the full course dataset; give its remaining ids a placeholder row.
    with open(INPUT2_SRC) as f:
        for line in f:
            *ids, label = [x.strip() for x in line.split(',')]
            for i in ids:
                if i and int(i) not in known:
                    movies.append((int(i), 'Movie {}'.format(i), 2005, label))
                    known.add(int(i))
    movies.sort()
    with open(GENOME_TAGS_SRC, newline='') as f:
        genome = [(int(r['tagId']), r['tag']) for r in csv.DictReader(f)]
    tag_ids = [t for t, _ in genome]
    genres = sorted({g for _, _, _, g in movies})

    write_csv('mlmovies.csv', ['movieid', 'moviename', 'year', 'genres'], movies)
    write_csv('genome-tags.csv', ['tagId', 'tag'], genome)

    # Each genre gets its own pool of tags; a movie is mostly tagged from its genre's pool.
    pools = {g: rng.sample(tag_ids, TAG_POOL_SIZE) for g in genres}
    tag_rows = []
    for movieid, _, year, genre in movies:
        first = datetime(max(year, 2005), 1, 1)
        # Like the real data: most movies have only a few tag rows.
        for _ in range(rng.choices([1, 2, 3, 4, 5, 6], weights=[25, 25, 20, 15, 10, 5])[0]):
            tagid = rng.choice(pools[genre]) if rng.random() < 0.8 else rng.choice(tag_ids)
            ts = random_time(rng, first, datetime(2010, 12, 31))
            tag_rows.append((rng.randint(1, NUM_TAGGERS), movieid, tagid, ts.strftime('%Y/%m/%d %H:%M:%S')))
    write_csv('mltags.csv', ['userid', 'movieid', 'tagid', 'timestamp'], tag_rows)

    # Ratings: popularity is skewed (a few movies get rated a lot), and users rate their favourite genres higher.
    popularity = [1.0 / (rank + 1) ** 1.0 for rank in range(len(movies))]
    order = movies[:]
    rng.shuffle(order)
    imdbid = {m[0]: rng.randint(100000, 9999999) for m in movies}
    rating_rows = []
    for userid in range(1, NUM_USERS + 1):
        favourites = set(rng.sample(genres, 2))
        rated = set()
        for movieid, _, year, genre in rng.choices(order, weights=popularity, k=rng.randint(50, 300)):
            if movieid in rated:
                continue
            rated.add(movieid)
            base = 4.2 if genre in favourites else 2.6
            rating = min(5, max(1, round(rng.gauss(base, 0.9))))
            ts = random_time(rng, datetime(max(year, 2005), 1, 1), datetime(2010, 12, 31))
            rating_rows.append((movieid, userid, imdbid[movieid], rating, ts.strftime('%Y-%m-%d %H:%M:%S')))
    write_csv('mlratings.csv', ['movieid', 'userid', 'imdbid', 'rating', 'timestamp'], rating_rows)
    write_csv('mlusers.csv', ['userid'], [(u,) for u in range(1, NUM_USERS + 1)])

    # Training labels for the classifiers, shaped like input2.csv: ~10 movies from each of the big genres.
    # (With many small classes, svm.py's C=0.17 makes "always no" the cheapest one-vs-rest fit.)
    with open(os.path.join(OUT_DIR, 'input.csv'), 'w') as f:
        for genre in genres:
            ids = [m[0] for m in movies if m[3] == genre]
            if len(ids) >= TRAIN_GENRE_MIN_MOVIES:
                f.write(' ,'.join(str(i) for i in sorted(rng.sample(ids, TRAIN_MOVIES_PER_GENRE))) + ',' + genre + '\n')
    print('wrote input.csv')


if __name__ == '__main__':
    main()
