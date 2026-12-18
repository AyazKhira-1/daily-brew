# assistant.py: the cheaper Brew Buddy. Builds on baseline.py.
#   1. order_handoff(): order-status messages get a fixed reply, with no LLM call
#   2. retrieve(): only the most relevant KB entries go into the prompt
#   3. EXTRA_RULES: optional brevity prompt, off by default (measured as rows 4 and 5)
import glob, re, sys, time

import yaml
from rank_bm25 import BM25Okapi

import baseline

SMALL_MODEL = "openai/gpt-oss-20b"
TOP_K = 3

EXTRA_RULES = (
    # v1 said "Answer in 1–3 short sentences" and dropped facts (results/v1_short_rule).
    "Be brief, but keep every time limit, storage condition and price that applies. "
    "Never mention KB IDs. Never offer to place, change, cancel or refund an order "
    "yourself; only offer to connect the customer to support.\n"
)

# ---------- 1. Fixed reply for order-status messages ----------
ORDER_ID = re.compile(r"\bDB\d{4,}\b", re.I)
ORDER_WORD = re.compile(r"\b(order|parcel|package|delivery|shipment|courier|tracking|saa?maa?n"
                        r"|my (coffee|beans|cold brew|bottles?))\b", re.I)
# Signs that the customer is waiting for an order that already exists.
WAITING = re.compile(
    r"(where('s| is| are) (my|the) (order|parcel|package|delivery|shipment|courier|coffee)\b"
    r"|\bstatus\b|\btracking\b|\bso late\b|\bstill waiting\b|\bship(ped)? yet\b"
    r"|(has|have|did|was|is)(n't|nt| not)\b.*\b(arrive|come|deliver|reach|receive|update|here)"
    r"|\b(never|not|nothing)\b.*\b(arrive|came|come|deliver|receive|reach|got)"
    r"|\bkab (tak )?(aa|mil|pahunch)|\bkaha+n?\b|\babhi tak\b|\bnahi+n? (mil|aa|hu|pahunch))", re.I)


def order_handoff(question):
    """Fixed reply for an order-status message, or None if the LLM should answer."""
    order_id = ORDER_ID.search(question)
    if not order_id and not (ORDER_WORD.search(question) and WAITING.search(question)):
        return None
    if order_id:
        return (f"I'm sorry about the trouble with your order {order_id.group().upper()}. "
                "I'm handing this over to our support team, who will check it and reply to you.")
    return ("I'm sorry your order hasn't reached you yet. Please share your order number "
            "(it starts with DB) and I'll hand this over to our support team to check.")


# ---------- 2. Retrieval ----------
STOPWORDS = set("a an and are at be can do does for how i if in is it me my of on or our "
                "the to we what which will with you your hai ka ke ki ko kya mein se".split())
# Customer words mapped to the words the KB uses (Hinglish and everyday English).
SYNONYMS = {
    "din": "days", "chalega": "opened finish", "last": "opened finish", "kharab": "sour",
    "price": "costs", "much": "costs", "kitne": "", "kitna": "", "daam": "costs", "pay": "costs",
    "charge": "shipping costs", "discount": "code off", "offer": "code off", "coupon": "code off",
    "cash": "cash cod", "freezer": "freeze", "wapas": "returned", "doodh": "milk",
    "broken": "damaged", "order": "orders", "long": "days",
}
MEDICAL = re.compile(
    r"pregnan|breast ?feed|\bheart\b|\bbp\b|blood pressure|medic|tablet|\bpills?\b|diabet|"
    r"doctor|anxiety|allerg|dawai|garbh|\bbimar", re.I)


def tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        for t in SYNONYMS.get(w, w).split():
            if t not in STOPWORDS:
                out.append(re.sub(r"(ing|ed|es|s)$", "", t) if len(t) > 4 else t)
    return out


def load_entries():
    return [e for p in sorted(glob.glob("kb/*")) for e in yaml.safe_load(open(p, encoding="utf-8"))]


ENTRIES = load_entries()
BM25 = BM25Okapi([tokens(e["topic"] + " " + e["text"]) for e in ENTRIES])


def retrieve(question, k=TOP_K):
    """Top k entries with a score above zero. Medical questions always include kb-003."""
    scores = BM25.get_scores(tokens(question))
    ranked = sorted(zip(scores, ENTRIES), key=lambda p: -p[0])
    hits = [e for s, e in ranked if s > 0][:k]
    if MEDICAL.search(question):
        safety = next(e for e in ENTRIES if e["id"] == "kb-003")
        hits = [safety] + [e for e in hits if e is not safety][:k - 1]
    return hits


# ---------- 3. Putting it together ----------
def answer(question, skip=True, concise=False, model=baseline.BIG_MODEL):
    # Default = row 3. concise=True was measured (row 4) and gave no clear benefit.
    start = time.time()
    fixed = order_handoff(question) if skip else None
    if fixed:
        return {"question": question, "answer": fixed, "input_tokens": 0, "output_tokens": 0,
                "latency_s": round(time.time() - start, 2), "cached_tokens": 0,
                "reasoning_tokens": 0, "route": "fixed-reply", "kb_ids": []}
    hits = retrieve(question)
    kb = "\n".join(f"- id: {e['id']}\n  topic: {e['topic']}\n  text: {e['text']}" for e in hits)
    system = baseline.SYSTEM_PROMPT
    if concise:
        system = system.replace("\nKNOWLEDGE BASE:", EXTRA_RULES + "\nKNOWLEDGE BASE:")
    text, tok_in, tok_out = baseline.call_llm(system.format(kb=kb), question, model)
    return {"question": question, "answer": text, "input_tokens": tok_in,
            "output_tokens": tok_out, "latency_s": round(time.time() - start, 2),
            **baseline.last_usage, "route": model, "kb_ids": [e["id"] for e in hits]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console would crash on ₹ and Hindi
    print(answer(" ".join(sys.argv[1:]) or input("Ask Brew Buddy: "))["answer"])
