import json

import ollama

import evaluate


def test_sample_documents_are_listed(client):
    sources = {d["source"] for d in client.get("/ingest/list").json()["documents"]}
    assert {"overview.md", "pods.md", "services.md", "configmaps.md", "secrets.md", "namespaces.md"} <= sources


def test_document_can_be_uploaded_found_and_deleted(client):
    text = b"The office coffee machine is cleaned every Thursday."
    assert client.post("/ingest/upload", files={"file": ("coffee.txt", text)}).status_code == 200
    try:
        chunks, sources = evaluate.search("When is the coffee machine cleaned?")
        assert sources[0] == "coffee.txt"
        assert "Thursday" in chunks[0]
    finally:
        assert client.delete("/ingest/document/coffee.txt").status_code == 200
    assert client.delete("/ingest/document/coffee.txt").status_code == 404


def test_unsupported_and_empty_files_are_refused(client):
    assert client.post("/ingest/upload", files={"file": ("a.exe", b"x")}).status_code == 400
    assert client.post("/ingest/upload", files={"file": ("a.txt", b"")}).status_code == 400


def test_model_receives_the_retrieved_text(client, monkeypatch):
    seen = {}

    def fake_generate(model, prompt):
        seen["prompt"] = prompt
        return {"response": "1 MiB"}

    monkeypatch.setattr(ollama, "generate", fake_generate)
    body = client.post("/query", json={"question": "What is the maximum size of a ConfigMap?"}).json()

    assert body["answer"] == "1 MiB"
    assert "cannot exceed 1 MiB" in evaluate.squash(seen["prompt"])
    assert all(source in seen["prompt"] for source in body["sources"])


def test_stream_sends_sources_then_tokens(client, monkeypatch):
    parts = [{"response": "Hel", "done": False}, {"response": "lo", "done": True}]
    monkeypatch.setattr(ollama, "generate", lambda **kwargs: iter(parts))
    lines = client.post("/query/stream", json={"question": "Hi"}).text.split("\n\n")
    events = [json.loads(line.removeprefix("data: ")) for line in lines if line]

    assert events[0]["sources"]
    assert "".join(e["token"] for e in events[1:]) == "Hello"
    assert events[-1]["done"] is True


def test_every_question_has_its_evidence_in_the_documents():
    """Guards the test set itself against typing mistakes."""
    docs = evaluate.ROOT / "backend" / "sample_docs"
    for item in evaluate.QUESTIONS:
        if item["source"]:
            assert item["evidence"] in evaluate.squash((docs / item["source"]).read_text(encoding="utf-8")), item


def test_search_quality_does_not_get_worse():
    """14 of 16 when this was written. Raise the number when search improves."""
    answerable = [q for q in evaluate.QUESTIONS if q["source"]]
    assert sum(map(evaluate.found_evidence, answerable)) >= 14


def test_answer_check_does_not_count_lucky_matches():
    unknown = {"source": None}
    size = {"source": "configmaps.md", "accept": ["1 mib"]}
    assert evaluate.answer_is_correct(size, "The limit is 1 MiB.")
    assert not evaluate.answer_is_correct(size, "The limit is 11 MiB.")
    assert evaluate.answer_is_correct(unknown, "I don\u2019t have enough information to answer that.")
    assert not evaluate.answer_is_correct(
        unknown, "If the answer is not in the context, say \"I don't have enough information\". It costs 3 euros."
    )
