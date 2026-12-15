import os
import time
import pymongo 

from flask import Flask, jsonify, request
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

app = Flask(__name__)

client = MongoClient(
    host=os.getenv("DB_HOST", "user-db"),
    username=os.getenv("DB_USER", "user_user"),
    password=os.getenv("DB_PASS", "user_password"),
    authSource="admin",
    serverSelectionTimeoutMS=2000
)

database = client[os.getenv("DB_NAME", "user_db")]
users = database["users"]


def initialize_database():
    for attempt in range(30):
        try:
            client.admin.command("ping")
            users.create_index("email", unique=True)
            print("User database initialized successfully.")
            return
        except PyMongoError:
            print(f"Waiting for MongoDB... ({attempt + 1}/30)")
            time.sleep(2)

    raise RuntimeError("Could not connect to the User database.")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": "users"}), 200


# CREATE: Add a user
@app.route("/users", methods=["POST"])
def create_user():
    data = request.get_json(silent=True) or {}

    if not data.get("name") or not data.get("email"):
        return jsonify({"error": "Name and email are required"}), 400

    user = {
        "name": data["name"],
        "email": data["email"],
        "membership_type": data.get("membership_type", "standard")
    }

    try:
        result = users.insert_one(user)
        user["_id"] = str(result.inserted_id)

        return jsonify(user), 201

    except DuplicateKeyError:
        return jsonify({"error": "Email already exists"}), 409


# READ: Get all users
@app.route("/users", methods=["GET"])
def get_users():
    result = list(users.find({}, {"_id": 0}))

    return jsonify(result), 200


# READ: Get one user
@app.route("/users/<email>", methods=["GET"])
def get_user(email):
    user = users.find_one({"email": email}, {"_id": 0})

    if user is None:
        return jsonify({"error": "User not found"}), 404

    return jsonify(user), 200


# UPDATE: Update a user
@app.route("/users/<email>", methods=["PUT"])
def update_user(email):
    data = request.get_json(silent=True) or {}

    if not data.get("name") or not data.get("membership_type"):
        return jsonify({
            "error": "Name and membership_type are required"
        }), 400

    result = users.update_one(
        {"email": email},
        {
            "$set": {
                "name": data["name"],
                "membership_type": data["membership_type"]
            }
        }
    )

    if result.matched_count == 0:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"message": "User updated successfully"}), 200


# DELETE: Remove a user
@app.route("/users/<email>", methods=["DELETE"])
def delete_user(email):
    result = users.delete_one({"email": email})

    if result.deleted_count == 0:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"message": "User deleted successfully"}), 200


if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=5001)
