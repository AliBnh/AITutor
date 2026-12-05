"""Browser acceptance against the production web build and the real gateway."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright


@contextmanager
def serve(dist, gateway, origin):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.dispatch()
        def do_POST(self):
            self.dispatch()
        def do_DELETE(self):
            self.dispatch()
        def dispatch(self):
            path = urlsplit(self.path).path
            if path.startswith("/api/"):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length) if length else None
                headers = {name: self.headers[name] for name in
                           ("Content-Type", "Authorization", "Cookie", "Origin") if name in self.headers}
                try:
                    upstream = urlopen(Request(gateway + self.path, body, headers, method=self.command), timeout=12)
                except HTTPError as error:
                    upstream = error
                with upstream:
                    self.send_response(upstream.status)
                    for name in ("Content-Type", "Cache-Control", "Set-Cookie"):
                        for value in upstream.headers.get_all(name, []):
                            self.send_header(name, value)
                    data = upstream.read()
            else:
                target = (dist / path.lstrip("/")).resolve()
                if not target.is_relative_to(dist):
                    self.send_error(404)
                    return
                target = target if target.is_file() else dist / "index.html"
                data = target.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(target)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *_):
            return

    address = urlsplit(origin)
    with ThreadingHTTPServer((address.hostname, address.port), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()


def browser_checks(root: Path, gateway: str, origin: str, reset_limit):
    import os

    engines = os.getenv("AITUTOR_BROWSERS", "chromium,firefox,webkit").split(",")
    with serve(root / "apps/web/dist", gateway, origin), sync_playwright() as playwright:
        for engine_name in engines:
            reset_limit()
            engine = getattr(playwright, engine_name)
            with engine.launch() as browser:
                context = browser.new_context(viewport={"width": 320, "height": 760})
                page = context.new_page()
                page.goto(origin + "/espace")
                expect(page.get_by_role("heading", name="Se connecter")).to_be_visible()
                page.locator("main").get_by_role("link", name="Créer un compte").click()
                page.get_by_role("button", name="Créer un compte").click()
                expect(page.get_by_role("alert")).to_be_visible()
                email = engine_name + "@browser.example.test"
                page.get_by_label("Prénom").fill("Lina")
                page.get_by_label("Nom", exact=True).fill("Test")
                page.get_by_label("Adresse e-mail").fill(email)
                page.get_by_label("Mot de passe").fill("Browser-test-2026")
                page.get_by_role("button", name="Créer un compte").click()
                expect(page.get_by_text("Bonjour Lina.")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth") == 320
                assert any(cookie["name"] == "aitutor_refresh" and cookie["httpOnly"] for cookie in context.cookies())
                assert page.evaluate("localStorage.length") == 0
                page.set_viewport_size({"width": 1920, "height": 1080})
                page.reload()
                expect(page.get_by_text("Bonjour Lina.")).to_be_visible()
                page.evaluate("navigator.serviceWorker.ready.then(() => true)")
                context.set_offline(True)
                expect(page.get_by_text("Vous êtes hors ligne.", exact=False)).to_be_visible()
                context.set_offline(False)
                expect(page.get_by_role("button", name="Se déconnecter")).to_be_visible()
                page.get_by_role("button", name="Se déconnecter").click()
                expect(page.get_by_role("heading", name="Se connecter")).to_be_visible()
                page.get_by_label("Adresse e-mail").fill(email)
                page.get_by_label("Mot de passe").fill("Browser-test-2026")
                page.get_by_role("button", name="Se connecter").click()
                expect(page.get_by_text("Bonjour Lina.")).to_be_visible()
                context.close()
            print(f"PASS: {engine_name} register, restore, offline, logout and login (320px and 1920px)", flush=True)
        reset_limit()
