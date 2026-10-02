import os

_client = None
_db = None


def get_client_db():
    """MongoDB in cloud mode; SQLite-backed local store when USE_LOCAL_DB=1 (desktop .exe)."""
    global _client, _db
    if _db is not None:
        return _client, _db
    if os.environ.get("USE_LOCAL_DB") == "1":
        from localstore import LocalClient
        path = os.environ.get("LOCAL_DB_PATH", os.path.join(os.path.expanduser("~"), "guide_map_creator.db"))
        _client = LocalClient(path)
        _db = _client["local"]
    else:
        from pymongo import MongoClient
        _client = MongoClient(os.environ["MONGO_URL"])
        _db = _client[os.environ["DB_NAME"]]
    return _client, _db
