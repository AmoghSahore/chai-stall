import os
import time
from contextlib import contextmanager
from decimal import Decimal

import psycopg2
from flask import Flask, flash, redirect, render_template, request, url_for
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "chai-stall-local-development")

MENU = [
    ("Masala Chai", Decimal("30.00")),
    ("Ginger Chai", Decimal("25.00")),
    ("Elaichi Chai", Decimal("35.00")),
    ("Chocolate Chai", Decimal("45.00"))
]
_initialized = False


def connect_db():
    url = os.environ.get("DATABASE_URL")
    if url:
        return psycopg2.connect(url, connect_timeout=3)
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("DB_NAME", "chaistall"),
        user=os.environ.get("DB_USER", "postgres"),
        password=os.environ.get("DB_PASSWORD", "postgres"),
        connect_timeout=3,
    )


@contextmanager
def db_connection():
    conn = connect_db()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize_db(attempts=1, delay=2):
    global _initialized
    for attempt in range(attempts):
        try:
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""CREATE TABLE IF NOT EXISTS menu_items (
                        id SERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL UNIQUE,
                        price NUMERIC(10, 2) NOT NULL CHECK (price > 0))""")
                    cur.execute("""CREATE TABLE IF NOT EXISTS orders (
                        id SERIAL PRIMARY KEY, customer_name VARCHAR(100) NOT NULL,
                        menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
                        quantity INTEGER NOT NULL CHECK (quantity > 0),
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                    cur.executemany("INSERT INTO menu_items (name, price) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING", MENU)
            _initialized = True
            return True
        except psycopg2.Error as exc:
            app.logger.warning("Database initialization failed (%s/%s): %s", attempt + 1, attempts, exc)
            if attempt + 1 < attempts:
                time.sleep(delay)
    return False


@app.get("/")
def index():
    global _initialized
    try:
        if not _initialized and not initialize_db():
            raise psycopg2.OperationalError("Database unavailable")
        with db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT id, name, price FROM menu_items ORDER BY id")
                menu = cur.fetchall()
                cur.execute("""SELECT orders.customer_name, orders.quantity, orders.created_at,
                    menu_items.name, menu_items.price, orders.quantity * menu_items.price AS total
                    FROM orders JOIN menu_items ON menu_items.id = orders.menu_item_id
                    ORDER BY orders.created_at DESC, orders.id DESC""")
                orders = cur.fetchall()
        return render_template("index.html", menu=menu, orders=orders, db_error=False)
    except psycopg2.Error:
        _initialized = False
        return render_template("index.html", menu=[], orders=[], db_error=True), 503


@app.post("/order")
def place_order():
    global _initialized
    name = request.form.get("customer_name", "").strip()
    try:
        item_id = int(request.form.get("menu_item_id", ""))
        quantity = int(request.form.get("quantity", ""))
        if not name or len(name) > 100 or item_id < 1 or not 1 <= quantity <= 100:
            raise ValueError
    except ValueError:
        flash("Please provide a name, a valid chai, and a quantity from 1 to 100.", "error")
        return redirect(url_for("index"))
    try:
        if not _initialized and not initialize_db():
            raise psycopg2.OperationalError("Database unavailable")
        with db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO orders (customer_name, menu_item_id, quantity) SELECT %s, id, %s FROM menu_items WHERE id = %s RETURNING id", (name, quantity, item_id))
                if cur.fetchone() is None:
                    flash("Please choose an available chai.", "error")
                    return redirect(url_for("index"))
        flash("Your order is in! We'll have your chai ready soon.", "success")
    except psycopg2.Error:
        _initialized = False
        flash("We couldn't save your order. Please try again shortly.", "error")
    return redirect(url_for("index"))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def database_health():
    try:
        with db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return {"status": "ok", "database": "connected"}
    except psycopg2.Error:
        return {"status": "error", "database": "unavailable"}, 503


# Retry at process startup; subsequent requests also retry if PostgreSQL was late.
initialize_db(attempts=int(os.environ.get("DB_STARTUP_RETRIES", "5")), delay=float(os.environ.get("DB_RETRY_DELAY", "2")))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
