# Daily Brew: Brew Buddy and the order support tool

Take-home assignment, Parts B and C.

- **Part B:** Brew Buddy now costs about **₹12 per 1,000 questions instead of ₹37 (68% less)**, with the same score, 14/15.
- **Part C:** a small web tool that answers "Where is my order?" for the support team.

## Run it

Needs Python 3.11 or newer. Part C and the checks work without an API key.

```powershell
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python tests/check_support.py   # free offline checks
python tests/check_rules.py
python support/app.py           # Part C: open http://127.0.0.1:5000
```

For Part B, copy `.env.example` to `.env` and add a free [Groq](https://console.groq.com) key:

```powershell
python assistant.py "cold brew kitne din chalega?"
python run_eval.py --table      # table from the saved results, no API calls
python baseline.py              # rerun the baseline (15 calls)
python run_eval.py              # rerun rows 2-5 (about 56 calls)
python judge.py --table         # LLM-judge summary from saved marks, no API calls
python judge.py                 # rerun the judge (75 calls, on a separate model's limit)
```

The last two overwrite the saved results. Groq's free limits are 8,000 tokens a minute and 100 requests a day per model, so a rerun pauses often.

## Part B results

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---|---|---|---|---|
| 1. Baseline | 1,022 | 96 | 37.29 | 0.79 | 14 |
| 2. Retrieval | 279 | 88 | 14.21 | 0.76 | 14 |
| **3. Retrieval + fixed order reply (final)** | **240** | **73** | **12.09** | **0.87** | **14** |
| 4. Row 3 + brevity prompt | 278 | 69 | 12.94 | 0.68 | 14 |
| 5. Row 4 on the smaller model | 278 | 60 | 6.34 | 0.48 | 14 |

Rows 1–4 use `openai/gpt-oss-120b` and row 5 uses `openai/gpt-oss-20b`, both on Groq.

**Cost formula:** `(avg input tokens × input price + avg output tokens × output price) ÷ 1,000,000 × 1,000 × 92`

| Model | Input $/M | Cached input $/M | Output $/M |
|---|---|---|---|
| gpt-oss-120b | 0.33 | 0.17 | 0.71 |
| gpt-oss-20b | 0.17 | 0.09 | 0.36 |

Prices are from Groq's model pages on 15 Dec 2026, at ₹92 per dollar. Example for the baseline: (1,022 × 0.33 + 96 × 0.71) ÷ 1,000,000 × 1,000 × 92 ≈ ₹37.3.

### How far to trust these numbers

- **Scoring:** the AI suggested a mark for each answer against `eval/expected.md`, and I reviewed and agreed them. It was not blind scoring.
- **Order of work:** the expected answers were written before the first run, but committed just after it because git had no identity set up.
- **Few runs:** the table is one run per row. A second run of rows 1 and 3 cost ₹36.85 and ₹12.08. 15 questions can't prove the two are equally good, only that no drop showed up.
- **Latency:** too noisy to rank the rows. Waiting for rate limits is not included.
- **Prompt caching:** Groq discounts repeated input. With the discount we received, the baseline costs ₹36.54. A busy live bot would get more cache hits, so the real saving could be smaller than 68%.
- **Row 4 was reworded after seeing its results.** The first wording scored 12/15 at ₹11.45 because it dropped facts. Those answers are in `results/v1_short_rule/`.

### Bonus: LLM as judge

`python judge.py` asks a second model to mark all 75 saved answers good or bad against `eval/expected.md`, with the KB included so it can spot invented facts. The judge is `qwen/qwen3.8-27b`, a different model family from the gpt-oss models that wrote the answers, so no model grades itself. `python judge.py --table` reprints the summary for free. The judge prompt was written before its first run and has not been changed.

| Version | Judge: good (out of 15) | Me: good (out of 15) | Agree (out of 15) | Disagree on |
|---|---|---|---|---|
| 1. Baseline | 13 | 14 | 14 | Q4 |
| 2. Retrieval | 14 | 14 | 15 | - |
| 3. Retrieval + fixed order reply | 13 | 14 | 14 | Q5 |
| 4. Row 3 + brevity prompt | 13 | 14 | 14 | Q5 |
| 5. Row 4 on the smaller model | 12 | 14 | 13 | Q5, Q9 |

The judge also marked bad every answer I marked bad. It agreed on 70 of 75 answers, and in all 5 disagreements it was stricter than me:

- **Row 1, Q4:** it called the offer to connect to support "invented". That offer comes from the bot's own system prompt, which the judge did not see.
- **Rows 3–5, Q5:** the fixed order reply says order numbers "start with DB". That is true in the order data but not written in the KB.
- **Row 5, Q9:** it wanted a Hindi reply, but `expected.md` allows simple English.

My hand marks remain the score in the main table. Reasons for every mark are in `results/judge/`.

### What each version got wrong

- **Row 1, Q6 (angry customer):** used the 7-day return window wrongly and showed internal KB IDs.
- **Row 2, Q6:** asked for an order number the customer had already given.
- **Rows 3 and 4, Q2:** said 7 days but left out keeping it in the fridge.
- **Row 5, Q15:** added ₹399 + ₹49 + ₹30 and got ₹429 instead of ₹478.

### Why these choices

- **Retrieval (BM25, top 3 entries):** input was 83% of the baseline cost, so it was the first thing to cut. BM25 is free, fast and easy to debug with 17 entries. A small synonym list handles Hinglish. Medical questions always include the health entry.
- **Fixed reply for order status:** the bot can't look up orders, so an LLM adds cost and can invent policy, as in Q6. A missed message just goes to the LLM.
- **Brevity prompt, not used:** it cost more than row 3 and did not score better.
- **Smaller model, not used:** it is half the price, but a wrong total is a bad mistake to make with a customer.
- **Answer cache, not built:** 15 different questions would never hit it, so I could not measure it here.

**Known gaps:** the order rule still misses wording such as "mera parcel kidhar hai". Row 3 sometimes adds general brewing tips that are not in the KB.

### Bonus: launching in Dubai

I'd keep one codebase and add a config per country, for example `config/in.yaml` and `config/ae.yaml`, holding currency, languages, delivery times, shipping fees, support contact and model. The KB would split into `kb/common/` (brewing, storage, caffeine, health) and `kb/in/` or `kb/ae/` (prices, offers, shipping, returns), and retrieval would load common plus one country. The country comes from the storefront, never from a guess based on language. Arabic needs its own synonyms and fixed replies, or multilingual embeddings instead of BM25, plus its own 15-question test set checked by an Arabic speaker. India's tests would run on every change so Dubai can't break them.

## Part C: "Where is my order?"

- **Search** by phone (with or without +91), order ID or AWB. Shows all of that customer's orders, newest first.
- **Suggested reply** for every open ticket, based on order status and editable. Saving closes the ticket; the tool does not send messages.
- **Flags** for orders shipped over 7 days ago and not delivered, and customers with more than one open ticket.

**Choices to know about**

- The reply uses the latest order placed *before* the ticket. Using the latest order overall gave one October ticket a reply about a November order. Other undelivered orders are shown too.
- The 7 days count from the order date because the data has no shipping date, so some flags may be a day or two early.
- "Today" is fixed at 28 Nov 2026 to match the sample data. Set `SUPPORT_TODAY=now` for the real date.
- `python support/generate_data.py` recreates the same 1,000 orders and 40 tickets. Delete `data/support.db` afterwards to reload them.
- It has no login and only listens on your own computer.

### Would search still be fast with 1 lakh orders?

Yes. The tool uses SQLite with B-tree indexes: the primary key on `order_id`, one on `awb`, and one on `(customer_phone, created_at)`. A B-tree finds a customer in O(log n) steps instead of reading every row, and with the date in the same index the orders are already sorted. A hash map would also find exact matches fast, but would not keep them in date order.

Measured on 100,000 orders with `python support/benchmark.py`:

| | Median | What SQLite does |
|---|---|---|
| No index | 3.3 ms | Reads all rows, then sorts |
| With index | 0.006 ms | Goes straight to the customer's rows |

Without an index the time grows with the number of orders. Extra indexes make writes slightly slower, which is fine here.

## With another week

1. Finish a third run, grow the test set to 50+ real questions, and score it blind.
2. Connect the bot to the order database so it can answer order status itself.
3. Store a real shipping date and use it for the 7-day flag.
4. Add login and WhatsApp/email sending to the support tool.
5. Try embeddings for Hinglish and compare them with the synonym list.
