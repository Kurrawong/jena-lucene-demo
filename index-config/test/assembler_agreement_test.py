#!/usr/bin/env python3
"""Start the fork's Fuseki on each example in rule_cases.py and read the outcome.

For a passing example, Fuseki must serve /ds/query. For a failing example,
the log must contain the case's refusal fragment and /ds/query must not
answer, which shows that each rule in queries/checks/ is one the assembler
enforces at load. Each example runs in its own container, one at a time.

Usage: assembler_agreement_test.py [--image ghcr.io/kurrawong/fuseki-lucene-shacl:latest]
                                   [--only rule ...] [--kind fail|pass]
"""
import argparse
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

from rule_cases import CASES, definitions

HERE = pathlib.Path(__file__).resolve().parent
PORT = 3243


def served():
    try:
        with urllib.request.urlopen(f"http://localhost:{PORT}/ds/query?query=ASK%7B%7D", timeout=5) as r:
            return r.status == 200
    except (urllib.error.URLError, ConnectionError):
        return False


def run_case(image, label, index_iris, turtle, out):
    indexes = " ".join(f"<{iri}>" for iri in index_iris)
    head = (HERE / "fuseki-config.head.ttl").read_text().replace("<INDEX_IRI>", f"( {indexes} )")
    config = out / f"{label}.ttl"
    config.write_text(head + "\n" + turtle)
    name = f"index-config-agreement-{label.lower()}"
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", name, "--cpuset-cpus", "0-9",
                    "-p", f"127.0.0.1:{PORT}:3030",
                    "-v", f"{config}:/config.ttl:ro",
                    "-v", f"{HERE / 'sample-books.ttl'}:/data/sample.ttl:ro",
                    "-v", f"{HERE / 'sample-measurements.csv'}:/data/measurements.csv:ro", image],
                   check=True, capture_output=True)
    try:
        deadline = time.time() + 90
        up = False
        while time.time() < deadline:
            if served():
                up = True
                break
            state = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name],
                                   capture_output=True, text=True).stdout.strip()
            if state != "true":
                break
            time.sleep(1)
        logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
        return up, logs.stdout + logs.stderr
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="ghcr.io/kurrawong/fuseki-lucene-shacl:latest")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--kind", choices=["fail", "pass"])
    args = parser.parse_args()
    out = HERE / "out" / "agreement"
    out.mkdir(parents=True, exist_ok=True)
    refusals = {case["rule"]: case["refusal"] for case in CASES}

    failures = 0
    examples = [d for d in definitions()
                if (not args.only or d[0] in args.only) and (not args.kind or d[1] == args.kind)]
    for rule, kind, index_iris, turtle in examples:
        up, logs = run_case(args.image, f"{rule}-{kind}", index_iris, turtle, out)
        if kind == "pass":
            ok = up
            detail = "served" if up else "did not serve"
        else:
            ok = not up and refusals[rule] in logs
            detail = "served the dataset" if up else (
                "refused as expected" if ok else "refused, but without the expected message")
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}: {rule} {kind}: {detail}", flush=True)
        if not ok:
            errors = [line for line in logs.splitlines()
                      if "Exception" in line or "ERROR" in line or "rror" in line]
            print("    " + "\n    ".join(errors[:6]), flush=True)
    print(f"{len(examples) - failures} of {len(examples)} examples as expected")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
