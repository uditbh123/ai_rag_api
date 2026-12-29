"""Measures how good the RAG system is on tests/questions.json.

    python tests/evaluate.py              does search find the right passage?
    python tests/evaluate.py --answers    also ask the language model (needs Ollama)

The answer check only looks for expected words, so read the printed answers too.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import app  # noqa: E402

QUESTIONS = json.loads((ROOT / "tests" / "questions.json").read_text(encoding="utf-8"))
REFUSALS = ["don't have enough information", "does not contain", "doesn't contain", "not mentioned"]
# A model that repeats its instructions has not answered
PROMPT_ECHO = "if the answer is not in"


def squash(text):
    return " ".join(text.split())


def search(question):
    found = app.collection.query(query_texts=[question], n_results=app.N_RESULTS)
    return found["documents"][0], [m["source"] for m in found["metadatas"][0]]


def found_evidence(item):
    """True when one of the retrieved chunks is from the right page and holds the answer."""
    chunks, sources = search(item["question"])
    return any(
        source == item["source"] and item["evidence"] in squash(chunk)
        for chunk, source in zip(chunks, sources)
    )


def answer_is_correct(item, answer):
    text = squash(answer).lower().replace("’", "'")
    if PROMPT_ECHO in text:
        return False
    if item["source"] is None:
        return any(phrase in text for phrase in REFUSALS)
    # Whole words only, so that "pod" does not match "podman"
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in item["accept"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--answers", action="store_true")
    args = parser.parse_args()

    answerable = [q for q in QUESTIONS if q["source"]]
    hits = 0
    for item in answerable:
        hit = found_evidence(item)
        hits += hit
        print(f"{'found ' if hit else 'MISSED'}  {item['question']}")
    print(f"\nSearch found the right passage for {hits} of {len(answerable)} questions\n")

    if args.answers:
        correct = 0
        for item in QUESTIONS:
            answer = app.query(app.QueryRequest(question=item["question"])).answer
            good = answer_is_correct(item, answer)
            correct += good
            print(f"{'right' if good else 'WRONG'}  {item['question']}\n       {squash(answer)[:300]}")
        print(f"\n{app.MODEL_NAME} answered {correct} of {len(QUESTIONS)} questions correctly")


if __name__ == "__main__":
    main()
