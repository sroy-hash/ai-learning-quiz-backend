"""A stand-in for the Ollama server, for the full-journey test only (scripts/run_journey.sh, CI).

It is NOT an AI and is never used by the application: the test points OLLAMA_HOST at it on purpose.
Answers are built from the text in the prompt, so every other part (website, API, worker, database,
guardrails, validation) runs for real. It says nothing about the quality of a real model.

    python tests/fake_ollama.py 11500
"""

import json
import re
import sys
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DECODER = json.JSONDecoder()
WORD = re.compile(r"[a-z0-9]+")
STOP = set("the and for with that this from what which when where who how why are was were does into its can".split())
NOT_FOUND = "I could not find this in the course material."


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in WORD.findall(text.lower()) if len(w) > 2 and w not in STOP}


def json_after(prompt: str, marker: str):
    start = prompt.rindex(marker) + len(marker)
    return DECODER.raw_decode(prompt[start:].lstrip())[0]


def sentences(text: str) -> list[str]:
    """Whole sentences only. Headings have no full stop, so they are cut off at the last line break."""
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [line for part in parts if len((line := part.strip().split("\n")[-1]).split()) >= 7]


def wanted_mcq(prompt: str) -> int:
    return int(re.search(r"Number of MCQs: (\d+)", prompt).group(1))


def quiz(prompt: str) -> dict:
    sources = json_after(prompt, "MATERIAL:\n")
    facts = [(s, line) for s in sources for line in sentences(s["content"])]
    pool = sorted({w for _, line in facts for w in re.findall(r"[a-z]{6,}", line)})
    questions, used = [], set()
    if wanted_mcq(prompt) == 0:  # the app rejects a second question about the same fact, so start at the other end
        facts.reverse()
    wanted = ["mcq"] * wanted_mcq(prompt)
    wanted += ["fill_blank"] * int(re.search(r"fill-in-the-blank questions: (\d+)", prompt).group(1))
    for source, line in facts:
        if len(questions) == len(wanted):
            break
        candidates = [w for w in re.findall(r"\b[a-z]{6,}\b", line) if w not in used and line.count(w) == 1]
        if not candidates or line[:60] in prompt.split("ALREADY COVERED")[-1][-3000:] and "ALREADY COVERED" in prompt:
            continue
        answer = max(candidates, key=len)
        used.add(answer)
        base = {
            "type": wanted[len(questions)], "topic_ref": source["topic"], "source_refs": [source["id"]],
            "explanation": f"The material says: {answer}.",
        }
        if base["type"] == "mcq":
            others = [w for w in pool if w != answer and w not in line][:3]
            questions.append({
                **base, "text": f"Which word is missing? {line.replace(answer, '...')}",
                "options": [answer, *others], "correct_index": 0,
            })
        else:
            questions.append({**base, "text": line.replace(answer, "_____"), "accepted_answers": [answer]})
    return {"questions": questions}


def assignment(prompt: str) -> dict:
    goals = json_after(prompt, "OBJECTIVES:")
    source = json_after(prompt, "MATERIAL:")[0]
    count = int(re.search(r"exactly (\d+) task", prompt).group(1))
    return {
        "title": f"Practice: {goals[0]}",
        "instructions": "Answer in your own words.",
        "tasks": [
            {
                "title": f"Task {n + 1}", "prompt": f"{'; '.join(goals)}.", "expected_solution_points": goals,
                "topic_id": source["topic_id"], "source_chunk_ids": [source["chunk_id"]],
            }
            for n in range(count)
        ],
    }


def rewritten_task(prompt: str) -> dict:
    source = json_after(prompt, "MATERIAL:")[0]
    return {
        "title": "Rewritten task", "prompt": "Explain in your own words why surplus water has to leave the pot.",
        "expected_solution_points": ["Surplus water leaves the pot"],
        "topic_id": source["topic_id"], "source_chunk_ids": [source["chunk_id"]],
    }


def grade(prompt: str) -> dict:
    rubric = json_after(prompt, "RUBRIC:\n")
    scores = [
        {
            "criterion_name": c["name"], "max_points": c["max_points"],
            "awarded_points": round(c["max_points"] * 0.8, 1),
            "rationale": "Stand-in suggestion for the test.",
        }
        for c in rubric
    ]
    return {
        "criterion_scores": scores, "max_points": sum(c["max_points"] for c in rubric),
        "total_points": round(sum(s["awarded_points"] for s in scores), 2),
        "strengths": ["Handed in."], "improvements": [], "overall_feedback": "Stand-in feedback for the test.",
    }


def tutor(messages: list[dict]) -> str:
    prompt = messages[-1]["content"]
    if "<course_material>" not in prompt:
        return prompt.rsplit("Latest question:", 1)[-1].strip()
    question = words(prompt.rsplit("Question:", 1)[1])
    best = (0, "", "")
    for number, body in re.findall(r'<source id="(\d+)"[^>]*>(.*?)</source>', prompt, re.S):
        for line in sentences(body):
            best = max(best, (len(question & words(line)), line, number), key=lambda b: b[0])
    return f"{best[1].rstrip('.')} [{best[2]}]." if best[0] >= 2 else NOT_FOUND


def solve(prompt: str) -> dict:
    """Find the word that makes the sentence of the material complete."""
    solutions = []
    for block in re.split(r"^--- Q\d+ ---\nMaterial:\n", prompt, flags=re.M)[1:]:
        if "\nQuestion: " in block:
            material, rest = block.rsplit("\nQuestion: ", 1)
            text, *options = rest.strip().split("\n")
            line = text.removeprefix("Which word is missing? ")
            found = [o[0] for o in options if line.replace("...", o[3:]) in material]
        else:
            material, text = block.rsplit("\nSentence: ", 1)
            found = re.findall("(.+?)".join(map(re.escape, text.strip().split("_____"))), material)
        solutions.append({"index": len(solutions) + 1, "answer": found[0] if len(set(found)) == 1 else "none"})
    return {"solutions": solutions}


def answer(body: dict) -> str:
    prompt = body["messages"][-1]["content"]
    fields = (body.get("format") or {}).get("properties")
    if not fields:
        return tutor(body["messages"])
    if "questions" in fields:
        return json.dumps(quiz(prompt))
    if "solutions" in fields:
        return json.dumps(solve(prompt))
    if "rubric" in fields:
        parts = [("Understanding", "Explains the idea correctly"), ("Example", "Gives a fitting example")]
        return json.dumps({"rubric": [{"name": n, "description": d, "max_points": 5} for n, d in parts]})
    if "expected_solution_points" in fields:
        return json.dumps(rewritten_task(prompt))
    if "tasks" in fields:
        return json.dumps(assignment(prompt))
    if "criterion_scores" in fields:
        return json.dumps(grade(prompt))
    if "related" in fields:  # only asked when goal and material share no word, so the stand-in calls it unrelated
        return json.dumps({"material_topic": "", "related": "no"})
    if "useful_passages" in fields:
        return json.dumps({
            "statements": 1, "supported_statements": 1, "relevancy": 1.0, "useful_passages": [1],
            "reference_facts": 1, "covered_facts": 1,
        })
    if "targets_the_ai" in fields:
        return json.dumps({"targets_the_ai": False})
    if "supported" in fields:
        return json.dumps({"supported": True, "reason": ""})
    raise ValueError(f"unknown request: {sorted(fields)}")


def embed(text: str, size: int) -> list[float]:
    vector = [0.0] * size
    for word in words(text) or {"empty"}:
        vector[zlib.crc32(word.encode()) % size] += 1.0
    length = sum(x * x for x in vector) ** 0.5
    return [x / length for x in vector]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # "is it running?"
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            if self.path == "/api/embed":
                texts = [body["input"]] if isinstance(body["input"], str) else body["input"]
                size = body.get("dimensions") or 1536
                reply = {"embeddings": [embed(t, size) for t in texts], "prompt_eval_count": 1}
            else:
                reply = {
                    "message": {"role": "assistant", "content": answer(body)},
                    "done": True, "done_reason": "stop", "prompt_eval_count": 100, "eval_count": 20,
                }
            status = 200
        except Exception as exc:  # shown in the test log
            print(f"fake_ollama error: {type(exc).__name__}: {exc}", flush=True)
            status, reply = 400, {"error": str(exc)}
        payload = json.dumps({"model": body.get("model"), **reply}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
