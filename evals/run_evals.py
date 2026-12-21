"""Run evals/questions.jsonl against one agent implementation.

    PYTHONPATH=src uv run python evals/run_evals.py loop      # or: graph | prebuilt

An agent is any module in src/agent/ with `async run_agent(question) -> {answer, tools_called}`.
A question passes when (1) every expected tool was called and (2) the answer contains every
expected string (case-insensitive). Deliberately crude: it is a smoke test, not a benchmark.
"""

import asyncio
import importlib
import json
import sys
import time
from pathlib import Path


async def main(agent_name: str) -> int:
    run_agent = importlib.import_module(f"agent.{agent_name}").run_agent
    questions = [
        json.loads(l)
        for l in Path(__file__).with_name("questions.jsonl").read_text().splitlines()
        if l.strip()
    ]

    passed = 0
    for q in questions:
        start = time.perf_counter()
        try:
            out = await run_agent(q["question"])
        except Exception as exc:  # noqa: BLE001 - one broken question must not stop the run
            out = {"answer": f"ERROR: {exc!r}", "tools_called": []}
        seconds = time.perf_counter() - start

        tools_ok = set(q["expected_tools"]) <= set(out["tools_called"])
        missing = [s for s in q["expected_contains"] if s.lower() not in out["answer"].lower()]
        ok = tools_ok and not missing
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} {seconds:5.1f}s  {q['question']}")
        if not ok:
            print(f"       tools called: {out['tools_called']} (expected {q['expected_tools']})")
            print(f"       missing in answer: {missing}")
            print(f"       answer: {out['answer'][:300]!r}")

    print(f"\n{agent_name}: {passed}/{len(questions)} passed")
    return 0 if passed == len(questions) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "loop")))
