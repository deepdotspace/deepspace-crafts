#!/usr/bin/env python3
"""Judge every company in a CSV against one ICP question with a cheap Claude model through DeepSpace.

Batches 20 companies per request (one yes/no answer per company), runs requests in parallel,
and writes the input CSV back out with p_fit and fit columns. Calls run through
`deepspace integrations invoke anthropic/chat-completion`, billed to the DeepSpace account
(`deepspace auth login`), so no model API key is needed.

usage:
  python judge.py companies.csv out.csv \
      --question "Is this company a bank or savings institution that takes deposits?" \
      --yes "A deposit-taking bank or thrift" \
      --no  "Anything else: credit union, lender, fintech, vendor, association" \
      [--threshold 0.5] [--workers 4] [--batch 20] [--model claude-haiku-5-5]

The CSV needs a domain column. name/company_name, industry and description are used when present.
Standard library only.
"""
import argparse, csv, json, re, subprocess, sys, time
import concurrent.futures as cf

SYSTEM = ("You classify companies against one ICP question. For each company, return the probability "
          "(0 to 1) that the answer is yes, using the Yes and No criteria exactly as written. "
          'Reply with JSON only, keyed by each company\'s "id": {"0": 0.93, "1": 0.02, ...}.')


def call(target, body, attempts=4):
    """Run one integration call. Only a clear refusal (429, or a 5xx/overloaded from the provider) is retried."""
    for a in range(attempts):
        r = subprocess.run(["deepspace", "integrations", "invoke", target, "--json", "-y", "-f", "-",
                            "--timeout", "900000"],  # chat answers only when done; the CLI default is 120 s
                           input=json.dumps(body), capture_output=True, text=True)
        try:
            res = json.loads(r.stdout)
        except ValueError:
            res = {"ok": False, "error": (r.stdout + r.stderr)[-300:]}
        if res.get("ok"):
            return res["data"]
        if not re.search(r"\(429\b|API error (429|5\d\d)|rate.?limit|overloaded", str(res.get("error")), re.I):
            break
        time.sleep(2 ** a)
    raise RuntimeError(f"{target}: {res.get('error')}")


def card(row):
    return {"name": row.get("name") or row.get("company_name") or "",
            "domain": row.get("domain", ""),
            "linkedin_industry": row.get("industry", ""),
            "description": (row.get("description") or "")[:300]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--question", required=True)
    ap.add_argument("--yes", required=True)
    ap.add_argument("--no", required=True)
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--model", default="claude-haiku-5-5")
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.inp, newline="", encoding="utf-8")))
    chunks = [rows[i:i + a.batch] for i in range(0, len(rows), a.batch)]

    def run(ch):
        prompt = (f"Question: {a.question}\nYes: {a.yes}\nNo: {a.no}\n\n"
                  f"Companies:\n{json.dumps([{'id': str(i), **card(x)} for i, x in enumerate(ch)], ensure_ascii=False)}")
        try:
            d = call("anthropic/chat-completion", {"model": a.model, "max_tokens": 64 + 16 * len(ch), "system": SYSTEM,
                                                   "thinking": {"type": "disabled"},
                                                   "messages": [{"role": "user", "content": prompt}]})
            text = d["content"][0]["text"]
            answers = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
            return [float(answers[str(i)]) for i in range(len(ch))], d.get("costUsd") or 0
        except (RuntimeError, ValueError, KeyError, AttributeError) as e:
            print(f"chunk of {len(ch)} not judged ({str(e)[:200]}); marked p_fit blank", file=sys.stderr)
            return [None] * len(ch), 0

    cost = 0.0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for ch, (ps, c) in zip(chunks, ex.map(run, chunks)):
            cost += c
            for row, p in zip(ch, ps):
                row["p_fit"] = "" if p is None else f"{p:.3f}"
                row["fit"] = "" if p is None else ("yes" if p >= a.threshold else "no")

    fields = list(rows[0].keys()) if rows else ["domain", "p_fit", "fit"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    fits = sum(r["fit"] == "yes" for r in rows)
    unjudged = sum(r["fit"] == "" for r in rows)
    print(f"{len(rows)} in / {fits} fit / {unjudged} not judged, ${cost:.4f} via DeepSpace")


if __name__ == "__main__":
    main()
