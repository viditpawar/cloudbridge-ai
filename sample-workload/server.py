"""Small deterministic demonstration service using fictional operational documents."""

import json
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

DOCUMENTS = (
    {
        "title": "Synthetic data in demos",
        "body": "Use fictional records to test software and training workflows.",
    },
    {
        "title": "Workload access review",
        "body": "Record an owner and review application access on a regular schedule.",
    },
    {
        "title": "Service incident handoff",
        "body": "Record the revision, health status, and recovery steps during an incident.",
    },
)


def search(query: str):
    tokens = set(re.findall(r"[a-z0-9]+", query.casefold()))
    scored = []
    for document in DOCUMENTS:
        terms = set(re.findall(r"[a-z0-9]+", " ".join(document.values()).casefold()))
        if overlap := len(tokens & terms):
            scored.append((overlap, document))
    return [document for _, document in sorted(scored, key=lambda item: -item[0])]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        request = urlsplit(self.path)
        code = HTTPStatus.OK
        if request.path == "/":
            payload = {
                "application": "Healthcare Policy Assistant",
                "data": "fictional operational policies",
                "mode": "keyword retrieval",
            }
        elif request.path in ("/healthz", "/readyz"):
            payload = {"status": "ok"}
        elif request.path == "/search":
            query = parse_qs(request.query).get("q", [""])[0][:200]
            payload = {"documents": search(query)}
        else:
            code, payload = HTTPStatus.NOT_FOUND, {"detail": "Not found"}
        content = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_request(self, code="-", size="-"):
        # The query can contain user text. Never include it in access logs.
        self.log_message("%s %s", self.command, code)


if __name__ == "__main__":
    host = os.getenv("WORKLOAD_HOST", "127.0.0.1")
    with ThreadingHTTPServer((host, 8080), Handler) as server:
        server.serve_forever()
