Data
====
All scripts read following CSV files from 'phase1_dataset' folder in current working directory.
 - genome-tags.csv
 - imdb-actor-info.csv
 - mlmovies.csv
 - mlratings.csv
 - mltags.csv
 - mlusers.csv
 - movie-actor.csv

Requirements
============
 - Python 3.5 (with 'python3' binary in $PATH).
   Following python packages:
    * pandas
    * numpy

Invocation
==========
Following scripts can be executed respective to each task:
  - print_actor_vector
  - print_genre_vector
  - print_user_vector
  - differentiate_genre

Please note that genres are case-sensitive.

Samples
=======
All the scripts can be executed directly or with a 'python'/'python3' prefix (assuming python
binary points to Python3.5).

  $ ./print_actor_vector.py 256094 TF
  $ python3 print_actor_vector.py 256094 TF-IDF
  $ ./print_genre_vector.py Comedy TF
  $ ./print_genre_vector.py Sci-Fi TF-IDF
  $ ./print_user_vector.py 2456 TF
  $ ./print_user_vector.py 2456 TF-IDF
  $ ./differentiate_genre.py Sci-Fi Comedy TF-IDF-DIFF
  $ ./differentiate_genre.py Sci-Fi Comedy P-DIFF1
  $ ./differentiate_genre.py Sci-Fi Comedy P-DIFF2
