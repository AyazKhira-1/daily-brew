# "Where is my order?" tool. Run from the project root: python support/app.py
import os

from flask import Flask, abort, redirect, render_template, request, url_for

import db
from replies import suggest

app = Flask(__name__)
app.jinja_env.globals["is_overdue"] = db.is_overdue


def ticket_view(con, ticket):
    orders = db.customer_orders(con, ticket["customer_phone"])
    # A customer can't be asking about an order placed after they wrote, so use the latest
    # order from before the ticket. Fall back to the newest one if there is none.
    earlier = [o for o in orders if o["created_at"] <= ticket["created_at"]]
    latest = (earlier or orders or [None])[0]
    # They may also mean another order that is still on its way, so offer that reply too.
    others = [o for o in orders if o is not latest and o["status"] in ("packed", "shipped")]
    return {"t": ticket, "latest": latest, "reply": suggest(latest),
            "others": [{"o": o, "reply": suggest(o)} for o in others]}


@app.get("/")
def home():
    con = db.connect()
    try:
        q = request.args.get("q", "").strip()
        phone = db.find_phone(con, q) if q else None
        tickets = db.open_tickets(con)
        return render_template("index.html", q=q, phone=phone,
                               orders=db.customer_orders(con, phone) if phone else [],
                               tickets=[ticket_view(con, t) for t in tickets],
                               overdue=db.overdue_orders(con), repeat=db.repeat_customers(con),
                               today=db.today(), saved=request.args.get("saved"))
    finally:
        con.close()


@app.post("/tickets/<ticket_id>/reply")
def reply(ticket_id):
    text = request.form.get("reply", "").strip()
    if not text:
        abort(400, "The reply is empty.")
    con = db.connect()
    try:
        if not db.save_reply(con, ticket_id, text):
            abort(409, "This ticket does not exist or was already answered.")
    finally:
        con.close()
    return redirect(url_for("home", saved=ticket_id) + "#tickets")


if __name__ == "__main__":
    if not os.path.exists(db.DB_PATH):
        db.build()
    app.run(host="127.0.0.1", port=5000)
