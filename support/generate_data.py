# Grows the sample data to 1,000 orders and 40 tickets. Same seed = same files.
# The sample rows from the brief are kept exactly. Run: python support/generate_data.py
import csv, random
from datetime import datetime, timedelta

from faker import Faker

TODAY = datetime(2026, 11, 28, 10, 0)
N_ORDERS, N_TICKETS, N_CUSTOMERS = 1000, 40, 420

ORDER_COLS = "order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total".split(",")
SAMPLE_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", 540],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", 798],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", 747],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", 540],
]
TICKET_COLS = "ticket_id,customer_phone,created_at,channel,message,status".split(",")
SAMPLE_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]
PRICES = {"Cold Brew 6-pack": 540, "Beans 250g": 399, "Instant Coffee": 249}  # same as kb/
COURIERS = {"Delhivery": "DL", "BlueDart": "BD", "DTDC": "DT"}
PIN_PREFIXES = ["110", "400", "560", "380", "382", "411", "500", "600", "700", "302"]
MESSAGES = ["where is my order??", "mera order kab aayega?", "Tracking not updating since 3 days",
            "Any update on my delivery?", "order abhi tak nahi mila", "Please tell me the delivery date",
            "It's very late, I want a refund", "Courier never called me"]


def pick_status(age_days, rng):
    if age_days < 2:
        return "packed"
    if age_days < 7:
        return rng.choices(["packed", "shipped", "delivered"], [10, 60, 30])[0]
    return rng.choices(["shipped", "delivered", "returned"], [4, 90, 6])[0]


def main():
    rng, fake = random.Random(42), Faker("en_IN")
    Faker.seed(42)
    sample_phones = {o[1] for o in SAMPLE_ORDERS}
    phones = [p for p in (f"98765{n:05}" for n in rng.sample(range(100000), N_CUSTOMERS + 3))
              if p not in sample_phones][:N_CUSTOMERS]
    customers = [(p, f"{fake.first_name()} {fake.last_name()[0]}",
                  rng.choice(PIN_PREFIXES) + f"{rng.randint(1, 99):03}") for p in phones]

    n = N_ORDERS - len(SAMPLE_ORDERS)
    dates = sorted((TODAY - timedelta(minutes=rng.randint(60, 60 * 24 * 60))).replace(second=0) for _ in range(n))
    cutoff = datetime(2026, 11, 20)
    before = sum(d < cutoff for d in dates)
    awb_numbers = iter(rng.sample(range(100000, 880000), n))
    orders = []
    for i, d in enumerate(dates):
        # Older orders get IDs below the sample block, newer ones above it.
        number = 10231 - before + i if i < before else 10235 + i - before
        phone, name, pin = rng.choice(customers)
        status = pick_status((TODAY - d).total_seconds() / 86400, rng)
        courier = "" if status == "packed" else rng.choice(list(COURIERS))
        awb = f"{COURIERS[courier]}{next(awb_numbers)}" if courier else ""
        basket = {p: rng.choices([1, 2, 3], [75, 20, 5])[0] for p in rng.sample(list(PRICES), rng.choices([1, 2], [80, 20])[0])}
        total = sum(PRICES[p] * q for p, q in basket.items())
        total += 49 if total < 499 else 0  # shipping fee, as in kb-014
        orders.append([f"DB{number:05}", phone, name, d.isoformat(), status, courier, awb, pin,
                       ", ".join(f"{p} x{q}" for p, q in basket.items()), total])

    # Most tickets come from customers still waiting; some write twice.
    waiting = [o for o in orders if o[4] in ("shipped", "packed")]
    sources = rng.sample(waiting, 22) + rng.sample([o for o in orders if o[4] in ("delivered", "returned")], 9)
    sources += rng.sample(sources[:22], 6)
    rows = []
    for o in sources:
        start = datetime.fromisoformat(o[3])
        when = start + (TODAY - start) * rng.uniform(0.3, 0.98)
        rows.append([o[1], when.replace(microsecond=0).isoformat(), rng.choice(["whatsapp", "email", "instagram"]),
                     rng.choice(MESSAGES), "open" if rng.random() < 0.8 else "closed"])
    rows.append(["9876599999", "2026-11-27T16:20:00", "whatsapp", "where is my parcel", "open"])  # no orders
    rows.sort(key=lambda r: r[1])
    tickets = SAMPLE_TICKETS + [[f"T{503 + i}", *r] for i, r in enumerate(rows)]
    assert len(orders) + 4 == N_ORDERS and len(tickets) == N_TICKETS

    for path, cols, data in [("data/orders.csv", ORDER_COLS, SAMPLE_ORDERS + orders),
                             ("data/tickets.csv", TICKET_COLS, tickets)]:
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(data)
        print(path, len(data), "rows")


if __name__ == "__main__":
    main()
