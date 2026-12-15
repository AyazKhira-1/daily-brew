# SQLite storage and queries for the support tool.
import csv, os, re, sqlite3
from datetime import datetime, timedelta

DB_PATH = "data/support.db"
OVERDUE_DAYS = 7

SCHEMA = """
CREATE TABLE orders (
  order_id TEXT PRIMARY KEY, customer_phone TEXT NOT NULL, customer_name TEXT, created_at TEXT NOT NULL,
  status TEXT NOT NULL, courier TEXT, awb TEXT, pincode TEXT, items TEXT, total INTEGER);
CREATE TABLE tickets (
  ticket_id TEXT PRIMARY KEY, customer_phone TEXT NOT NULL, created_at TEXT NOT NULL, channel TEXT,
  message TEXT, status TEXT NOT NULL, reply TEXT, replied_at TEXT);
"""
# order_id is already indexed as the primary key. The phone index also holds the date,
# so a customer's orders come out newest first without a separate sort.
INDEXES = """
CREATE INDEX idx_orders_phone_date ON orders(customer_phone, created_at DESC);
CREATE INDEX idx_orders_awb ON orders(awb);
CREATE INDEX idx_orders_status_date ON orders(status, created_at);
CREATE INDEX idx_tickets_status_phone ON tickets(status, customer_phone);
"""


def today():
    """Fixed by default because the sample data is from November 2026.
    Set SUPPORT_TODAY=now for the real clock, or to a date like 2026-12-01."""
    value = os.environ.get("SUPPORT_TODAY", "2026-11-28T12:00:00")
    return datetime.now() if value == "now" else datetime.fromisoformat(value)


def connect(path=None):
    con = sqlite3.connect(path or DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def build(path=None, orders="data/orders.csv", tickets="data/tickets.csv"):
    """Create the database from the CSV files. Only used when it does not exist yet."""
    con = connect(path)
    con.executescript(SCHEMA + INDEXES)
    for table, src in [("orders", orders), ("tickets", tickets)]:
        with open(src, encoding="utf-8", newline="") as f:
            rows = [{k: (v or None) for k, v in r.items()} for r in csv.DictReader(f)]
        cols = list(rows[0])
        con.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join(':' + c for c in cols)})", rows)
    con.commit()
    con.close()


def find_phone(con, query):
    """Turn a phone number, order ID or AWB into the customer's phone number, or None."""
    q = re.sub(r"[\s-]", "", query).upper()
    digits = re.sub(r"^(\+?91|0)(?=\d{10}$)", "", q)
    if re.fullmatch(r"\d{10}", digits):
        return digits
    for column in ("order_id", "awb"):
        row = con.execute(f"SELECT customer_phone FROM orders WHERE {column} = ?", (q,)).fetchone()
        if row:
            return row["customer_phone"]
    return None


def customer_orders(con, phone):
    return con.execute("SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC", (phone,)).fetchall()


def is_overdue(order):
    """Shipped more than 7 days ago and not delivered. There is no shipped date in the data,
    so this counts from created_at and can flag an order a day or two early."""
    return order["status"] == "shipped" and today() - datetime.fromisoformat(order["created_at"]) > timedelta(days=OVERDUE_DAYS)


def overdue_orders(con):
    limit = (today() - timedelta(days=OVERDUE_DAYS)).isoformat(timespec="seconds")
    return con.execute("SELECT * FROM orders WHERE status = 'shipped' AND created_at < ? ORDER BY created_at", (limit,)).fetchall()


def open_tickets(con):
    return con.execute("SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at").fetchall()


def repeat_customers(con):
    """{phone: number of open tickets} for customers with more than one."""
    return dict(con.execute("SELECT customer_phone, COUNT(*) FROM tickets WHERE status = 'open' "
                            "GROUP BY customer_phone HAVING COUNT(*) > 1").fetchall())


def save_reply(con, ticket_id, text):
    done = con.execute("UPDATE tickets SET status = 'replied', reply = ?, replied_at = ? "
                       "WHERE ticket_id = ? AND status = 'open'",
                       (text, datetime.now().isoformat(timespec="seconds"), ticket_id)).rowcount
    con.commit()
    return done == 1
