
import os
import time

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request

app = Flask(__name__)


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "catalog-db"),
        database=os.getenv("DB_NAME", "catalog_db"),
        user=os.getenv("DB_USER", "catalog_user"),
        password=os.getenv("DB_PASS", "catalog_password")
    )


def initialize_database():
    for attempt in range(30):
        try:
            with get_db_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS books (
                            id SERIAL PRIMARY KEY,
                            title VARCHAR(255) NOT NULL,
                            author VARCHAR(255) NOT NULL,
                            isbn VARCHAR(50) UNIQUE NOT NULL,
                            published_year INTEGER
                        );
                    """)
            print("Catalog database initialized successfully.")
            return
        except psycopg2.OperationalError:
            print(f"Waiting for PostgreSQL... ({attempt + 1}/30)")
            time.sleep(2)

    raise RuntimeError("Could not connect to the Catalog database.")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": "catalog"}), 200


# READ: Get all books
@app.route("/catalog", methods=["GET"])
def get_books():
    with get_db_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT * FROM books ORDER BY id")
            books = cursor.fetchall()

    return jsonify([dict(book) for book in books]), 200


# READ: Get one book
@app.route("/catalog/<int:book_id>", methods=["GET"])
def get_book(book_id):
    with get_db_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                "SELECT * FROM books WHERE id = %s",
                (book_id,)
            )
            book = cursor.fetchone()

    if book is None:
        return jsonify({"error": "Book not found"}), 404

    return jsonify(dict(book)), 200


# CREATE: Add a book
@app.route("/catalog", methods=["POST"])
def create_book():
    data = request.get_json(silent=True) or {}

    required_fields = ["title", "author", "isbn"]

    if not all(data.get(field) for field in required_fields):
        return jsonify({"error": "Title, author and ISBN are required"}), 400

    try:
        with get_db_connection() as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    INSERT INTO books (title, author, isbn, published_year)
                    VALUES (%s, %s, %s, %s)
                    RETURNING *
                """, (
                    data["title"],
                    data["author"],
                    data["isbn"],
                    data.get("published_year")
                ))
                book = cursor.fetchone()

        return jsonify(dict(book)), 201

    except psycopg2.IntegrityError:
        return jsonify({"error": "A book with this ISBN already exists"}), 409


# UPDATE: Update an existing book
@app.route("/catalog/<int:book_id>", methods=["PUT"])
def update_book(book_id):
    data = request.get_json(silent=True) or {}

    required_fields = ["title", "author", "isbn"]

    if not all(data.get(field) for field in required_fields):
        return jsonify({"error": "Title, author and ISBN are required"}), 400

    with get_db_connection() as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("""
                UPDATE books
                SET title = %s,
                    author = %s,
                    isbn = %s,
                    published_year = %s
                WHERE id = %s
                RETURNING *
            """, (
                data["title"],
                data["author"],
                data["isbn"],
                data.get("published_year"),
                book_id
            ))
            book = cursor.fetchone()

    if book is None:
        return jsonify({"error": "Book not found"}), 404

    return jsonify(dict(book)), 200


# DELETE: Remove a book
@app.route("/catalog/<int:book_id>", methods=["DELETE"])
def delete_book(book_id):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM books WHERE id = %s RETURNING id",
                (book_id,)
            )
            deleted = cursor.fetchone()

    if deleted is None:
        return jsonify({"error": "Book not found"}), 404

    return jsonify({"message": "Book deleted successfully"}), 200


if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=5000)
