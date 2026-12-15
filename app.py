"""ARK Handoff. The ask path never reads the seed files or uses chat history."""
import argparse
import asyncio
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATASET = "ark_handoff_demo"
PROJECT = "Alder & Pine Remodeling"
QUESTION = "Can we launch, and what should I ask the client for?"
NOTE_QUERIES = {
    "client-chat.md": "What did the client already send for the website launch? Received assets and items.",
    "launch-notes.md": "What is still needed for website launch? Open requirements and blockers.",
}


def cognee_client():
    root = Path(os.environ.get("ARK_MEMORY_DIR", BASE / ".ark-memory")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("TELEMETRY_DISABLED", "true")
    os.environ.setdefault("EMBEDDING_PROVIDER", "fastembed")
    os.environ.setdefault("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    os.environ.setdefault("SYSTEM_ROOT_DIRECTORY", str(root / "system"))
    os.environ.setdefault("DATA_ROOT_DIRECTORY", str(root / "data"))
    import cognee

    cognee.config.system_root_directory(str(root / "system"))
    cognee.config.data_root_directory(str(root / "data"))
    return cognee


async def seed():
    client = cognee_client()
    for name in NOTE_QUERIES:
        await client.remember((BASE / "data" / name).read_text(), dataset_name=DATASET)
        print(f"Stored {name}", flush=True)


def text_parts(value):
    """Extract text from Cognee responses, not arbitrary representation strings."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in {"dataset_id", "dataset_name", "data_id", "node_id"}:
                yield from text_parts(v)
    elif isinstance(value, (tuple, list)):
        for v in value:
            yield from text_parts(v)
    elif callable(getattr(value, "model_dump", None)):
        yield from text_parts(value.model_dump())


def findings(passages, label):
    values = []
    for passage in passages:
        for value in re.findall(rf"\b{label}:\s*([^\r\n]+)", passage, re.I):
            value = value.strip(" .;*\t")
            if 1 <= len(value) <= 150 and value.casefold() not in {
                v.casefold() for v in values
            }:
                values.append(value)
    return values


async def ask(question, client=None):
    client = client or cognee_client()
    graph = await client.search(
        query_text=f"{PROJECT}. {question}",
        query_type=client.SearchType.GRAPH_COMPLETION,
        datasets=[DATASET],
        top_k=8,
        only_context=True,
    )
    graph_context = list(dict.fromkeys(x.strip() for x in text_parts(graph) if x.strip() and x.strip() not in {"[]", "{}"}))
    if not graph_context:
        return {"status": "Cannot verify", "reason": "Cognee returned no project graph context. No follow-up drafted.", "received": [], "needed": [], "evidence": {}}
    evidence = {}
    for source, focus in NOTE_QUERIES.items():
        result = await client.search(
            query_text=f"{PROJECT}. {question} {focus} Source: {source}",
            query_type=client.SearchType.CHUNKS,
            datasets=[DATASET],
            top_k=6,
        )
        matches = [
            excerpt.strip()
            for x in text_parts(result)
            for excerpt in re.split(r"(?im)(?=^source:)", x)
            if re.match(rf"(?im)^source:[ \t]*{re.escape(source)}[ \t]*$", excerpt)
        ]
        if matches:
            evidence[source] = list(dict.fromkeys(matches))[:3]

    received = findings(evidence.get("client-chat.md", []), "Received")
    needed = findings(evidence.get("launch-notes.md", []), "Needed")
    if not received or not needed:
        return {
            "status": "Cannot verify",
            "reason": "Cognee did not return both sources with usable evidence. No follow-up drafted.",
            "received": received,
            "needed": needed,
            "evidence": evidence,
            "graph_context": graph_context[:3],
        }

    received_norm = {v.casefold() for v in received}
    needed = [v for v in needed if v.casefold() not in received_norm]
    draft = None
    if needed:
        joined = " and ".join(needed) if len(needed) < 3 else ", ".join(needed[:-1]) + ", and " + needed[-1]
        draft = f"Hi! Thanks for sending everything so far. Could you confirm {joined}? That will help us finish the website launch. Thanks!"
    return {
        "status": "Not ready to launch" if needed else "No open blocker found in the recalled sources",
        "received": received,
        "needed": needed,
        "draft": draft,
        "evidence": evidence,
        "graph_context": graph_context[:3],
    }


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        files = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"), "/ui.js": ("ui.js", "text/javascript")}
        item = files.get(self.path)
        if not item:
            self.send_body(404, "text/plain", b"Not found")
            return
        filename, typ = item
        self.send_body(200, f"{typ}; charset=utf-8", (BASE / "web" / filename).read_bytes())

    def json_response(self, status, value):
        self.send_body(status, "application/json; charset=utf-8", json.dumps(value).encode())

    def do_POST(self):
        if self.path != "/api/ask":
            self.json_response(404, {"reason": "Not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_response(415, {"reason": "Expected JSON"})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 <= n <= 4096:
                raise ValueError
            obj = json.loads(self.rfile.read(n))
            question = obj.get("question")
            if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
                raise ValueError
        except (ValueError, AttributeError):
            self.json_response(400, {"reason": "Enter a question between 1 and 500 characters."})
            return
        try:
            result = asyncio.run(ask(question.strip()))
        except Exception as exc:
            print(f"Cognee retrieval failed: {type(exc).__name__}", file=sys.stderr)
            self.json_response(503, {"status": "Cannot verify", "reason": "Cognee recall failed. Check the local setup and seed the sample memory."})
            return
        self.json_response(200, result)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed")
    q = sub.add_parser("ask")
    q.add_argument("question", nargs="?", default=QUESTION)
    srv = sub.add_parser("serve")
    srv.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "seed":
        asyncio.run(seed())
    elif args.command == "ask":
        result = asyncio.run(ask(args.question))
        print(json.dumps(result, indent=2))
        if result["status"] == "Cannot verify":
            sys.exit(2)
    else:
        print(f"ARK Handoff · http://127.0.0.1:{args.port}", flush=True)
        HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
