# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
# Starter code from the brief. Changes: call_llm is filled in, rate-limit waits
# happen outside the latency timer, and the results file is written as UTF-8.
import glob, time, json

from dotenv import load_dotenv
from groq import Groq, RateLimitError

load_dotenv()

BIG_MODEL = "openai/gpt-oss-120b"
_client = None
last_usage = {}  # extra usage details of the latest call: cached and reasoning tokens


def load_kb():
    text = ""
    for path in sorted(glob.glob("kb/*")):
        text += open(path, encoding="utf-8").read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew
coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.

KNOWLEDGE BASE:
{kb}
"""


def call_llm(system, user, model=BIG_MODEL):
    """Returns (answer_text, input_tokens, output_tokens), as reported by Groq.
    Output tokens include the model's hidden reasoning, because it is billed."""
    global _client, last_usage
    if _client is None:
        # max_retries=0: the SDK would otherwise sleep inside our latency timer.
        _client = Groq(max_retries=0)
    r = _client.chat.completions.create(
        model=model,
        temperature=0,
        reasoning_effort="low",
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
    )
    u = r.usage
    last_usage = {
        "cached_tokens": getattr(u.prompt_tokens_details, "cached_tokens", 0) or 0,
        "reasoning_tokens": getattr(u.completion_tokens_details, "reasoning_tokens", 0) or 0,
    }
    return r.choices[0].message.content, u.prompt_tokens, u.completion_tokens


def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {"question": question, "answer": text,
            "input_tokens": tok_in, "output_tokens": tok_out,
            "latency_s": round(time.time() - start, 2), **last_usage}


def with_retry(fn, question, attempts=6):
    """Re-run the whole question after a rate limit, so waiting is never timed."""
    for i in range(attempts):
        try:
            return fn(question)
        except RateLimitError as e:
            wait = float(e.response.headers.get("retry-after", 15)) + 1
            if i == attempts - 1 or wait > 120:
                raise
            print(f"  rate limited, waiting {wait:.0f}s")
            time.sleep(wait)


if __name__ == "__main__":
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    results = [with_retry(answer, q) for q in questions]
    json.dump(results, open("results_baseline.json", "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)
    print("done:", len(results), "questions")
