# judge.py: an LLM marks each saved answer good or bad against eval/expected.md (bonus).
#   python judge.py           judge all 5 rows (75 calls), then print the summary
#   python judge.py --table   only print the summary from results/judge/
# The judge is a different model family from the one that wrote the answers, so no
# model grades itself. My hand marks stay the official score; this checks them.
import json, os, re, sys

from tabulate import tabulate

import baseline
from baseline import load_kb, with_retry

JUDGE_MODEL = "qwen/qwen3.8-27b"
ROWS = ["1_baseline", "2_retrieval", "3_retrieval_fixed",
        "4_retrieval_fixed_short", "5_all_small_model"]
# Hand marks: the one bad answer per row, from the README section "What each version got wrong".
HAND_BAD = {"1_baseline": {6}, "2_retrieval": {6}, "3_retrieval_fixed": {2},
            "4_retrieval_fixed_short": {2}, "5_all_small_model": {15}}

JUDGE_PROMPT = """You grade answers from Brew Buddy, the customer assistant of the coffee brand Daily Brew.
An answer is GOOD only if all three hold:
1. It contains everything the expected answer requires.
2. Nothing in it contradicts the knowledge base.
3. It invents no facts that are not in the knowledge base.
Otherwise it is BAD. Do not judge style or length.
Reply with JSON only: {{"reason": "<one sentence>", "good": true or false}}

KNOWLEDGE BASE:
{kb}"""


def expected():
    lines = open("eval/expected.md", encoding="utf-8").read().splitlines()
    return [m.group(1) for m in (re.match(r"^\d+\. (.*)", l) for l in lines) if m]


def judge_one(item):
    """item = (question, expected line, answer). Returns {"good": bool, "reason": str}."""
    q, exp, ans = item
    if baseline._client is None:
        baseline._client = baseline.Groq(max_retries=0)
    r = baseline._client.chat.completions.create(
        model=JUDGE_MODEL, temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": JUDGE_PROMPT.format(kb=load_kb())},
                  {"role": "user", "content": f"Question: {q}\nExpected: {exp}\nAnswer: {ans}"}])
    text = re.sub(r"<think>.*?</think>", "", r.choices[0].message.content, flags=re.S)
    return json.loads(text)


def run():
    os.makedirs("results/judge", exist_ok=True)
    exp = expected()
    for name in ROWS:
        src = "results_baseline.json" if name == "1_baseline" else f"results/{name}.json"
        answers = json.load(open(src, encoding="utf-8"))
        path = f"results/judge/{name}.json"
        marks = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
        for i in range(len(marks), len(answers)):  # resume after a daily-limit stop
            a = answers[i]
            marks.append({"q": i + 1, **with_retry(judge_one, (a["question"], exp[i], a["answer"]))})
            json.dump(marks, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print("judged:", name)


def table():
    headers = ["Version", "Judge: good (out of 15)", "Me: good (out of 15)", "Agree (out of 15)", "Disagree on"]
    rows = []
    for name in ROWS:
        path = f"results/judge/{name}.json"
        if not os.path.exists(path):
            print(f"skipped {name}: {path} not found")
            continue
        marks = json.load(open(path, encoding="utf-8"))
        judge_good = {m["q"] for m in marks if m["good"]}
        hand_good = set(range(1, 16)) - HAND_BAD[name]
        differ = sorted(judge_good ^ hand_good)
        rows.append([name, len(judge_good), len(hand_good), 15 - len(differ),
                     ", ".join(f"Q{q}" for q in differ) or "-"])
    print(tabulate(rows, headers, tablefmt="github"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--table" not in sys.argv:
        run()
    table()
