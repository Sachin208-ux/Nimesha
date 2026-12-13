"""Score an Explainer model on HELD-OUT stars using NIMESHA's own guardrails.

Works with any OpenAI-compatible chat endpoint:
  - baseline (local Ollama):   python -m scripts.eval_explainer --label base
  - fine-tuned model endpoint: python -m scripts.eval_explainer --label autoscientist \
        --base-url <endpoint>/v1 --model <model-id> --api-key <key>
Results are appended to data/pramana/explainer_eval.json (shown by /metrics after a 1-line edit).
"""

import argparse
import json
import random
import time

import httpx

from agents.explainer import ungrounded_numbers, verdict_problems
from app.core.config import BACKEND_DIR

TEST_FILE = BACKEND_DIR / "data" / "adaption" / "explainer_test.jsonl"
OUTPUT = BACKEND_DIR / "data" / "pramana" / "explainer_eval.json"


def generate(client, base_url, model, api_key, prompt):
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    r = client.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers=headers,
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 160,
        },
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="name for this model in the results, e.g. base")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--n", type=int, default=50, help="held-out examples to score")
    args = ap.parse_args()

    rows = [json.loads(line) for line in TEST_FILE.read_text(encoding="utf-8").splitlines()]
    sample = random.Random(42).sample(rows, min(args.n, len(rows)))  # same sample for every model

    grounded = consistent = both = errors = 0
    examples = []
    start = time.perf_counter()
    with httpx.Client() as client:
        for i, row in enumerate(sample, 1):
            evidence = json.loads(row["prompt"].split("EVIDENCE:\n", 1)[1])
            try:
                note = generate(client, args.base_url, args.model, args.api_key, row["prompt"])
            except Exception as exc:
                errors += 1
                print(f"[{i}] request failed: {exc}")
                continue
            ok_numbers = not ungrounded_numbers(note, evidence)
            ok_verdict = not verdict_problems(note, evidence["verdict"])
            grounded += ok_numbers
            consistent += ok_verdict
            both += ok_numbers and ok_verdict
            if len(examples) < 5:
                examples.append(
                    {
                        "verdict": evidence["verdict"],
                        "note": note,
                        "numbers_ok": ok_numbers,
                        "verdict_ok": ok_verdict,
                    }
                )
            print(
                f"[{i}/{len(sample)}] numbers={'ok' if ok_numbers else 'X'} "
                f"verdict={'ok' if ok_verdict else 'X'}"
            )

    scored = len(sample) - errors
    result = {
        "label": args.label,
        "model": args.model,
        "n_scored": scored,
        "errors": errors,
        "numbers_grounded_pct": round(100 * grounded / scored, 1) if scored else None,
        "verdict_consistent_pct": round(100 * consistent / scored, 1) if scored else None,
        "passes_both_guardrails_pct": round(100 * both / scored, 1) if scored else None,
        "seconds": round(time.perf_counter() - start),
        "examples": examples,
    }
    data = (
        json.loads(OUTPUT.read_text())
        if OUTPUT.exists()
        else {"held_out_test": str(TEST_FILE.name), "runs": []}
    )
    data["runs"] = [r for r in data["runs"] if r["label"] != args.label] + [result]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, indent=2))
    print(
        f"\n{args.label}: passes both guardrails {result['passes_both_guardrails_pct']}% "
        f"(numbers {result['numbers_grounded_pct']}%, "
        f"verdict {result['verdict_consistent_pct']}%) on {scored} held-out notes"
    )


if __name__ == "__main__":
    main()
