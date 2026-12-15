# Phone search on 1 lakh (100,000) orders, with and without the index.
import random, sqlite3, statistics, time
import db

rng = random.Random(1)
SQL = "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC"
con = sqlite3.connect(":memory:")
con.executescript(db.SCHEMA)
con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", (
    (f"DB{i:06}", f"98{rng.randrange(40000):08}", "Test C", f"2026-{rng.randint(1, 11):02}-{rng.randint(1, 28):02}T10:00:00",
     "delivered", "DTDC", f"DT{i:06}", "560034", "Beans 250g x2", 798) for i in range(100_000)))
phones = [f"98{rng.randrange(40000):08}" for _ in range(200)]
for label in ("no index", "with index"):
    if label == "with index":
        con.executescript(db.INDEXES)
    ms = []
    for p in phones:
        t = time.perf_counter()
        con.execute(SQL, (p,)).fetchall()
        ms.append((time.perf_counter() - t) * 1000)
    plan = "; ".join(r[3] for r in con.execute("EXPLAIN QUERY PLAN " + SQL, ("x",)))
    print(f"{label}: median {statistics.median(ms):.3f} ms, slowest {max(ms):.3f} ms | {plan}")
