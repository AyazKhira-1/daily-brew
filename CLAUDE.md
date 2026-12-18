# Daily Brew take-home

Made-up D2C coffee brand. Part B: make the Brew Buddy assistant cheaper without worse answers. Part C: order lookup tool for support.

## Structure
- `kb/kb.yaml`: knowledge base. `baseline.py` reads every file in `kb/`, so put nothing else there.
- `baseline.py`: starter code and the Groq call. `assistant.py`: the cheaper version, imports from it.
- `run_eval.py`: runs and compares versions. `results/`: saved answers.
- `judge.py`: LLM judge (qwen) marks saved answers; `results/judge/`. Hand marks stay official.
- `eval/`: questions, expected answers, rule and retrieval cases.
- `support/`: Flask + SQLite tool. `data/`: its CSV files.
- `tests/`: free offline checks.

## Run (from the project root)
- `python tests/check_rules.py` and `python tests/check_support.py` after every change
- `python assistant.py "question"`, `python support/app.py`
- `python run_eval.py --table` is free. Other `run_eval.py` modes and `baseline.py` use a daily limit of 100 requests per model, so ask first.

## Conventions
- Plan before code. Keep it small; the author must be able to explain every line.
- Open files with `encoding="utf-8"`. Windows otherwise breaks on ₹ and Hindi.
- Change one thing per results row. Never time rate-limit waits.
- Prices in `kb/kb.yaml` and `support/generate_data.py` must match.

## Do not
- Change the baseline prompt or the given KB entries and sample rows.
- Edit `eval/expected.md` to fit results. If a prompt changes after seeing results, say so and keep the old ones.
- Invent scores or numbers. The author confirms all good/bad marks.
- Let the bot give medical advice or promise refunds.
- Commit `.env`, `Gutbasket/` or `data/*.db`.
