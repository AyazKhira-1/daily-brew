# Turns a Claude Code session file (.jsonl) into readable Markdown without private details.
#   python ai-logs/export_log.py <session.jsonl> ai-logs/session-1.md
# Left out: system messages, hidden reasoning and file contents. Long outputs are cut.
import json, re, sys

LIMIT = 3000


def clean(t):
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)
    t = t.replace("\0", "")
    t = re.sub(r"(?m)^.*(\.lnk|\.url|desktop\.ini| Resume)\s*$\n?", "", t)  # personal Desktop files
    t = re.sub(r"[\w.+-]+@(?!anthropic\.com)[\w-]+\.[\w.]+", "[email removed]", t)
    t = re.sub(r"gsk_\w+", "[key removed]", t)
    t = re.sub(r"\borg_\w+", "[org removed]", t)
    t = re.sub(r"([\\/]Users[\\/]+)\w+", r"\1me", t)
    t = re.sub(r"C--Users-[^-]+-", "C--Users-me-", t)
    t = re.sub(r"(?<=/Users/)\w+|\bayazk\b", "me", t)
    return t.strip()


def cut(t):
    return t if len(t) <= LIMIT else t[:LIMIT] + f"\n[... {len(t) - LIMIT} more characters cut]"


def block(t):
    return "~~~~\n" + cut(clean(t)) + "\n~~~~\n"


out, tools = ["# Claude Code session\n"], {}
for line in open(sys.argv[1], encoding="utf-8"):
    e = json.loads(line)
    if e.get("type") not in ("user", "assistant") or e.get("isMeta") or e.get("isSidechain"):
        continue
    content = e["message"]["content"]
    for b in [{"type": "text", "text": content}] if isinstance(content, str) else content:
        if b["type"] == "text" and clean(b["text"]):
            out.append(f"## {'Me' if e['type'] == 'user' else 'Claude'}\n\n{clean(b['text'])}\n")
        elif b["type"] == "tool_use":
            tools[b["id"]] = b["name"]
            i = b["input"]
            out.append(f"**Tool: {b['name']}** {clean(i.get('description', ''))}\n")
            out.append(block(i.get("command") or json.dumps(i, ensure_ascii=False)))
        elif b["type"] == "tool_result" and tools.get(b["tool_use_id"]) != "Read":
            c = b.get("content") or ""
            text = c if isinstance(c, str) else "\n".join(x.get("text", "") for x in c)
            if clean(text):
                out.append("Output:\n" + block(text))
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write("\n".join(out))
print(sys.argv[2], len(out), "parts")
