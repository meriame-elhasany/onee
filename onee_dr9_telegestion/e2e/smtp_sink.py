"""
Serveur SMTP de test pour les tests de bout en bout (bibliothèque standard uniquement).

- Port SMTP : reçoit les e-mails émis par l'application et les garde en mémoire.
- API HTTP de contrôle (JSON) :
    GET  /health    -> {"ok": true}
    GET  /messages  -> liste des e-mails reçus (en-têtes décodés + corps texte/HTML)
    POST /reset     -> vide la boîte et rétablit le service
    POST /down      -> simule une panne (421 à la connexion)
    POST /up        -> rétablit le service

Usage : python e2e/smtp_sink.py --smtp-port 2525 --api-port 2526
"""

import argparse
import asyncio
import json
import threading
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MESSAGES = []
STATE = {"down": False}
LOCK = threading.Lock()


def _decode(raw: bytes, envelope_from: str, envelope_to: list) -> dict:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    text = msg.get_body(preferencelist=("plain",))
    html = msg.get_body(preferencelist=("html",))
    return {
        "envelope_from": envelope_from,
        "envelope_to": envelope_to,
        "from": str(msg.get("From", "")),
        "to": str(msg.get("To", "")),
        "reply_to": str(msg.get("Reply-To", "")),
        "bcc": str(msg.get("Bcc", "")),
        "subject": str(msg.get("Subject", "")),
        "text": text.get_content() if text else "",
        "html": html.get_content() if html else "",
    }


def _address(arg: str) -> str:
    return arg.split(":", 1)[1].strip().split(" ")[0].strip("<>")


async def handle_smtp(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    async def reply(*lines: str):
        writer.write("".join(line + "\r\n" for line in lines).encode())
        await writer.drain()

    with LOCK:
        down = STATE["down"]
    if down:
        await reply("421 4.3.2 Service indisponible (panne simulee)")
        writer.close()
        return

    await reply("220 onee-e2e-sink ESMTP")
    envelope_from, envelope_to = "", []
    try:
        while True:
            line = await reader.readline()
            if not line:
                break
            command = line.decode("utf-8", "replace").strip()
            verb = command.upper()
            if verb.startswith("EHLO"):
                await reply("250-onee-e2e-sink", "250-8BITMIME", "250-SMTPUTF8", "250 OK")
            elif verb.startswith("HELO"):
                await reply("250 onee-e2e-sink")
            elif verb.startswith("MAIL FROM:"):
                envelope_from, envelope_to = _address(command), []
                await reply("250 OK")
            elif verb.startswith("RCPT TO:"):
                envelope_to.append(_address(command))
                await reply("250 OK")
            elif verb == "DATA":
                await reply("354 Fin des donnees par <CRLF>.<CRLF>")
                chunks = []
                while True:
                    data_line = await reader.readline()
                    if data_line in (b".\r\n", b".\n", b""):
                        break
                    if data_line.startswith(b".."):
                        data_line = data_line[1:]
                    chunks.append(data_line)
                message = _decode(b"".join(chunks), envelope_from, envelope_to)
                with LOCK:
                    MESSAGES.append(message)
                await reply("250 OK message accepte")
            elif verb in ("RSET", "NOOP"):
                await reply("250 OK")
            elif verb == "QUIT":
                await reply("221 Au revoir")
                break
            else:
                await reply("502 Commande non geree")
    finally:
        writer.close()


class ControlHandler(BaseHTTPRequestHandler):
    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._json({"ok": True})
        elif self.path == "/messages":
            with LOCK:
                self._json(list(MESSAGES))
        else:
            self._json({"error": "introuvable"}, 404)

    def do_POST(self):
        with LOCK:
            if self.path == "/reset":
                MESSAGES.clear()
                STATE["down"] = False
            elif self.path == "/down":
                STATE["down"] = True
            elif self.path == "/up":
                STATE["down"] = False
            else:
                self._json({"error": "introuvable"}, 404)
                return
        self._json({"ok": True, "down": STATE["down"]})

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--smtp-port", type=int, default=2525)
    parser.add_argument("--api-port", type=int, default=2526)
    args = parser.parse_args()

    api = ThreadingHTTPServer((args.host, args.api_port), ControlHandler)
    threading.Thread(target=api.serve_forever, daemon=True).start()

    async def serve():
        server = await asyncio.start_server(handle_smtp, args.host, args.smtp_port)
        print(f"[smtp-sink] SMTP {args.host}:{args.smtp_port} | API http://{args.host}:{args.api_port}", flush=True)
        async with server:
            await server.serve_forever()

    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
