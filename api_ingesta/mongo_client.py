from datetime import datetime, timezone
from pymongo import MongoClient
from bson.objectid import ObjectId
from django.conf import settings


def get_mongo_collection():
    client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[settings.MONGO_DB_NAME]
    return db['raw_logs']


def insert_raw_log(payload: dict) -> str:
    collection = get_mongo_collection()
    doc = {
        'raw_payload': payload,
        'ingested_at': datetime.now(timezone.utc),
    }
    result = collection.insert_one(doc)
    return str(result.inserted_id)


def get_raw_log_by_id(mongo_id: str) -> dict | None:
    try:
        collection = get_mongo_collection()
        doc = collection.find_one({'_id': ObjectId(mongo_id)})
        if doc:
            doc['_id'] = str(doc['_id'])
        return doc
    except Exception:
        return None


def delete_raw_log(mongo_id: str) -> bool:
    try:
        collection = get_mongo_collection()
        res = collection.delete_one({'_id': ObjectId(mongo_id)})
        return res.deleted_count > 0
    except Exception:
        return False