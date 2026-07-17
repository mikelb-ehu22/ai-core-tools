"""
Mattin AI — AgentCore Runtime S3 code example
Escucha POST /invocations en :8080, recibe {"message": "..."} y responde.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class InvocationHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/invocations":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        try:
            payload = json.loads(body)
            message = payload.get("message", "")
        except Exception:
            message = body.decode("utf-8", errors="replace")

        # ---- Tu lógica de agente aquí ----
        reply = f"[AgentCore S3 echo] {message}"
        # ----------------------------------

        response = json.dumps({"message": reply}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, *args):
        pass  # silenciar logs de acceso


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), InvocationHandler)
    print("AgentCore Runtime agent listening on :8080")
    server.serve_forever()
