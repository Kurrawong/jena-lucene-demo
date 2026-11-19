#!/usr/bin/env python3
"""Start the fork's Fuseki on each case in breaches.py and read the outcome.

For the valid case, Fuseki must serve /ds/query. For every other case, the
log must contain the case's refusal fragment and /ds/query must not answer,
which shows that the rule check-definition reports is one the assembler
enforces at load. Each case runs in its own container, one at a time.

Usage: assembler_agreement_test.py [--image ghcr.io/kurrawong/fuseki-lucene-shacl:latest]
                                   [--only rule ...]
"""
import argparse
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

from breaches import CASES

HERE = pathlib.Path(__file__).resolve().parent
PORT = 3243


def served():
    try:
        with urllib.request.urlopen(f"http://localhost:{PORT}/ds/query?query=ASK%7B%7D", timeout=5) as r:
            return r.status == 200
    except (urllib.error.URLError, ConnectionError):
        return False


def run_case(image, case, out):
    indexes = " ".join(f"<{iri}>" for iri in case["indexes"])
    head = (HERE / "fuseki-config.head.ttl").read_text().replace("<INDEX_IRI>", f"( {indexes} )")
    config = out / f"{case['rule']}.ttl"
    config.write_text(head + "\n" + case["turtle"])
    name = f"index-config-agreement-{case['rule'].lower()}"
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", name, "--cpuset-cpus", "0-9",
                    "-p", f"127.0.0.1:{PORT}:3030",
                    "-v", f"{config}:/config.ttl:ro",
                    "-v", f"{HERE / 'sample-books.ttl'}:/data/sample.ttl:ro", image],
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
    args = parser.parse_args()
    out = HERE / "out" / "agreement"
    out.mkdir(parents=True, exist_ok=True)

    failures = 0
    cases = [c for c in CASES if not args.only or c["rule"] in args.only]
    for case in cases:
        up, logs = run_case(args.image, case, out)
        if case["refusal"] is None:
            ok = up
            detail = "served" if up else "did not serve"
        else:
            ok = not up and case["refusal"] in logs
            detail = "served the dataset" if up else (
                "refused as expected" if ok else "refused, but without the expected message")
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}: {case['rule']}: {detail}")
        if not ok:
            errors = [line for line in logs.splitlines()
                      if "Exception" in line or "ERROR" in line or "rror" in line]
            print("    " + "\n    ".join(errors[:6]))
    print(f"{len(cases) - failures} of {len(cases)} cases as expected")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
