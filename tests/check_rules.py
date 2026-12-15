# Free offline checks for the order rule and retrieval. Run: python tests/check_rules.py
import os, sys
sys.path.insert(0, os.getcwd())
import yaml
from assistant import order_handoff, retrieve

load = lambda p: yaml.safe_load(open(p, encoding="utf-8"))
fails = 0
cases = load("eval/order_rule_cases.yaml")
qs = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
cases += [{"text": q, "handoff": i in (5, 6)} for i, q in enumerate(qs, 1)]
for c in cases:
    if bool(order_handoff(c["text"])) != c["handoff"]:
        fails += 1
        print("RULE WRONG:", c)
rc = load("eval/retrieval_cases.yaml")
for c in rc:
    got = [e["id"] for e in retrieve(c["q"])]
    if not set(c["need"]) <= set(got):
        fails += 1
        print("RETRIEVAL MISS:", c, "got", got)
print(f"{len(cases)} rule cases, {len(rc)} retrieval cases, {fails} failures")
sys.exit(bool(fails))
