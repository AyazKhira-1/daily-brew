# AI notes

AI tool: Claude Code. Logs are in `ai-logs/`.

## 3 things the AI got wrong

**1. The short-answer rule made answers worse.**
I noticed the baseline answers were long. The AI suggested adding "Answer in 1–3 short sentences". Checking each answer against `expected.md` showed the score fell from 14 to 12: it dropped "keep it in the fridge" and the 1–2 days to ship. A new wording brought the score back to 14, but cost more than not having the rule (₹12.94 against ₹12.09). Fix: left it out of the final version.

**2. The order-status rule passed its tests but was wrong.**
The AI wrote both the rule and its test messages, and all 29 passed. Trying 10 new messages showed 6 mistakes. "Where is your coffee grown, and can I order it?" got a "sorry your order is late" reply. Fix: tightened the rule and added those messages to `eval/order_rule_cases.yaml`.

**3. Support replies could be about the wrong order.**
The AI matched each ticket to the customer's latest order. All tests passed, but a screenshot of the page showed an October ticket with a reply about a November order. Fix: use the latest order placed before the ticket. This changed 4 of 33 replies, and `tests/check_support.py` now checks it.

Also: the AI predicted output tokens might be the main cost. The baseline run showed input was 83%.

## 1 decision I made against the AI's suggestion

TODO: write this yourself.
