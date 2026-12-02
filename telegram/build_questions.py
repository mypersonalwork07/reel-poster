"""Build questions.json (poll-ready, within Telegram limits) from a job's q_all.json.
Usage: python build_questions.py <q_all.json> <PREFIX> [--final-dir DIR]  -> merges into questions.json
Keys = queue path names used by the Instagram poster (e.g. queue/VJ_Q01.mp4). Only reels that exist in FINAL are kept."""
import json, re, sys, pathlib
HERE = pathlib.Path(__file__).parent
QL, OL, EL = 300, 100, 200   # Telegram limits: question, option, explanation

def fit(en, hi, limit):
    s = f"{en} {hi}".strip() if hi else en
    return s if len(s) <= limit else (en if len(en) <= limit else en[:limit-1].rstrip() + "…")

def split_hi(t):
    m = re.search(r"\s*\[([^\]]*[\u0900-\u097f][^\]]*)\]\s*$", t)
    return (t[:m.start()].strip(), "[" + m.group(1).strip() + "]") if m else (t.strip(), "")

def explain(sol):
    sol = re.sub(r"\s+", " ", sol).strip()
    if len(sol) <= EL: return sol
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", sol):
        if len((out + " " + s).strip()) <= EL: out = (out + " " + s).strip()
        else: break
    return out or sol[:EL-1].rsplit(" ", 1)[0] + "…"

def build(q):
    stem = " ".join(q["stem"]).strip() if len(q["stem"]) == 1 else "\n".join(q["stem"]).strip()
    en, hi = split_hi(stem)
    question = fit(en, hi, QL)
    opts = []
    for o in q["opts"]:
        o = re.sub(r"^\(?[a-dA-D]\)\s*", "", o.strip()); e, h = split_hi(o); opts.append(fit(e, h, OL))
    return {"question": question, "options": opts, "correct": "abcd".index(q["ans"].lower()), "explanation": explain(q["sol"])}

if __name__ == "__main__":
    qa, prefix = sys.argv[1], sys.argv[2]
    fd = pathlib.Path(sys.argv[sys.argv.index("--final-dir")+1]) if "--final-dir" in sys.argv else None
    Q = json.load(open(qa, encoding="utf-8"))["Q"]
    out = json.load(open(HERE/"questions.json", encoding="utf-8")) if (HERE/"questions.json").exists() else {}
    for f in sorted(fd.glob("*_Q*_final.mp4")):
        n = int(re.search(r"_Q(\d+)_", f.name).group(1))
        out[f"queue/{prefix}_Q{n:02d}.mp4"] = build(Q[n-1])
    json.dump(out, open(HERE/"questions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(out), "questions")
