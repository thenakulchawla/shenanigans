import mongoengine as db


def initialize_db(app):
    db.connect(**app.config["MONGODB_SETTINGS"])
