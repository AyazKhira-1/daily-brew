# Checks for the support tool, on a temporary database. Run: python tests/check_support.py
import csv, os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "support"))
os.environ["SUPPORT_TODAY"] = "2026-11-28T12:00:00"
import db
db.DB_PATH = os.path.join(tempfile.mkdtemp(), "test.db")
from app import app, ticket_view
from generate_data import SAMPLE_ORDERS
from datetime import datetime

db.build()
con = db.connect()
ids = lambda q: [o["order_id"] for o in db.customer_orders(con, db.find_phone(con, q))]
asha = ["DB10233", "DB10231"]
for q in ("9876500011", "+91 98765 00011", "09876500011", "DB10231", "db10233", "DL883201"):
    assert ids(q) == asha, q
assert db.find_phone(con, "DB99999") is None and db.find_phone(con, "None") is None

rows = list(csv.DictReader(open("data/orders.csv", encoding="utf-8")))
assert len(rows) == len({r["order_id"] for r in rows}) == 1000
assert [list(r.values()) for r in rows[:4]] == [[str(x) for x in o] for o in SAMPLE_ORDERS]
awbs = [r["awb"] for r in rows if r["awb"]]
assert len(awbs) == len(set(awbs)) and all(bool(r["awb"]) == (r["status"] != "packed") for r in rows)

# Flags, recomputed from the CSV without the app's SQL
expect = {r["order_id"] for r in rows if r["status"] == "shipped"
          and (db.today() - datetime.fromisoformat(r["created_at"])).total_seconds() > 7 * 86400}
assert {o["order_id"] for o in db.overdue_orders(con)} == expect and "DB10231" in expect
assert all(db.is_overdue(o) for o in db.overdue_orders(con))
opened = [t["customer_phone"] for t in csv.DictReader(open("data/tickets.csv", encoding="utf-8")) if t["status"] == "open"]
assert db.repeat_customers(con) == {p: opened.count(p) for p in opened if opened.count(p) > 1} != {}

views = {t["ticket_id"]: ticket_view(con, t) for t in db.open_tickets(con)}
assert views["T501"]["latest"]["order_id"] == "DB10233" and "packed" in views["T501"]["reply"]
assert [x["o"]["order_id"] for x in views["T501"]["others"]] == ["DB10231"]
assert "came back to us" in views["T502"]["reply"]
# The suggested order must not be newer than the ticket when an older one exists
for v in views.values():
    older = [o for o in db.customer_orders(con, v["t"]["customer_phone"]) if o["created_at"] <= v["t"]["created_at"]]
    assert not older or v["latest"]["order_id"] == older[0]["order_id"], v["t"]["ticket_id"]
assert any(v["latest"] is None for v in views.values())

web = app.test_client()
page = web.get("/?q=DL883201").text
assert "DB10233" in page and "<script>alert" not in web.get("/?q=<script>alert(1)</script>").text
assert web.post("/tickets/T501/reply", data={"reply": " "}).status_code == 400
assert web.post("/tickets/T501/reply", data={"reply": "edited text"}).status_code == 302
assert web.post("/tickets/T501/reply", data={"reply": "again"}).status_code == 409
assert tuple(con.execute("SELECT status, reply FROM tickets WHERE ticket_id='T501'").fetchone()) == ("replied", "edited text")
print(f"all support checks passed: {len(expect)} overdue orders, {len(views)} open tickets, "
      f"{len(db.repeat_customers(con))} customers with several open tickets")
