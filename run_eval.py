# run_eval.py: runs rows 2-5 on the 15 questions and prints the comparison table.
#   python run_eval.py          run the rows, save results/, print the table
#   python run_eval.py 4 5      run only those rows
#   python run_eval.py --repeat 2   run rows 1 and 3 again as run 2, into results/repeats/
#   python run_eval.py --table  only print the table from saved results
# Row 1 comes from results_baseline.json (python baseline.py).
import json, os, sys

import assistant
import baseline
from baseline import BIG_MODEL, with_retry

USD_INR = 92  # rate given on 2026-12-15
# USD per million tokens: input, cached input, output (Groq model pages, 2026-12-15)
PRICES = {BIG_MODEL: (0.33, 0.17, 0.71), assistant.SMALL_MODEL: (0.17, 0.09, 0.36)}

ROWS = {
    "2_retrieval": dict(skip=False, concise=False),
    "3_retrieval_fixed": dict(skip=True, concise=False),
    "4_retrieval_fixed_short": dict(skip=True, concise=True),
    "5_all_small_model": dict(skip=True, concise=True, model=assistant.SMALL_MODEL),
}


def cost_per_1000(results, model, cached=False):
    """Rupees per 1,000 questions = avg tokens x price per million / 1e6 x 1000 x USD_INR."""
    p_in, p_cached, p_out = PRICES[model]
    usd = 0
    for r in results:
        hit = r["cached_tokens"] if cached else 0
        usd += ((r["input_tokens"] - hit) * p_in + hit * p_cached + r["output_tokens"] * p_out) / 1e6
    return usd / len(results) * 1000 * USD_INR


def table():
    print("| Version | Avg in | Avg out | Cost/1,000 (₹) | With cache discount (₹) | Avg latency (s) | Avg words |")
    print("|---|---|---|---|---|---|---|")
    for name in ["1_baseline", *ROWS]:
        path = "results_baseline.json" if name == "1_baseline" else f"results/{name}.json"
        rs = json.load(open(path, encoding="utf-8"))
        model = ROWS.get(name, {}).get("model", BIG_MODEL)
        avg = lambda f: sum(map(f, rs)) / len(rs)
        print(f"| {name} | {avg(lambda r: r['input_tokens']):.0f} | {avg(lambda r: r['output_tokens']):.0f} "
              f"| {cost_per_1000(rs, model):.2f} | {cost_per_1000(rs, model, True):.2f} "
              f"| {avg(lambda r: r['latency_s']):.2f} | {avg(lambda r: len(r['answer'].split())):.0f} |")


def repeat(run):
    """Save after every question, so a daily-limit stop can be resumed with the same command."""
    os.makedirs("results/repeats", exist_ok=True)
    qs = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    for name, fn in [("1_baseline", baseline.answer),
                     ("3_retrieval_fixed", lambda q: assistant.answer(q, **ROWS["3_retrieval_fixed"]))]:
        path = f"results/repeats/{name}_run{run}.json"
        rs = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
        for q in qs[len(rs):]:
            rs.append(with_retry(fn, q))
            json.dump(rs, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"{path}: {len(rs)} answers, {cost_per_1000(rs, BIG_MODEL):.2f} rupees per 1,000, "
              f"{sum(r['latency_s'] for r in rs) / len(rs):.2f}s")


if __name__ == "__main__":
    if "--repeat" in sys.argv:
        repeat(int(sys.argv[sys.argv.index("--repeat") + 1]))
        sys.exit()
    if "--table" not in sys.argv:
        os.makedirs("results", exist_ok=True)
        qs = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
        only = sys.argv[1:]
        for name, opts in ROWS.items():
            if only and name[0] not in only:
                continue
            rs = [with_retry(lambda q: assistant.answer(q, **opts), q) for q in qs]
            json.dump(rs, open(f"results/{name}.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            print("done:", name)
    table()
