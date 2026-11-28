import base64
import hashlib
import hmac
import http.client
import ipaddress
import json
import logging
import resource
import ssl
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

SUPERVISOR_IP = "172.30.32.2"
MAX_BODY = 128 * 1024
PRIVATE_NETWORKS = tuple(ipaddress.ip_network(network) for network in
                         ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class ProxyError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    authorization: str
    fingerprint: str

    @classmethod
    def load(cls, options):
        if not isinstance(options, dict):
            raise ProxyError("Tillaggets konfigurering maste vara ett objekt med server_ip, server_port, username, password och certificate_sha256.")
        try:
            host = ipaddress.IPv4Address(options.get("server_ip"))
        except (TypeError, ValueError):
            raise ProxyError("server_ip: ange LXC:ns privata IPv4-adress utan https://, port eller sokvag.") from None
        if not any(host in network for network in PRIVATE_NETWORKS):
            raise ProxyError("server_ip: adressen maste ligga inom 10/8, 172.16/12 eller 192.168/16.")
        port = options.get("server_port")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ProxyError("server_port: ange ett heltal mellan 1 och 65535, normalt 443. Anvand inte citationstecken i YAML.")
        for key, maximum in (("username", 256), ("password", 1024)):
            value = options.get(key)
            if (not isinstance(value, str) or not 1 <= len(value) <= maximum or
                    any(ord(char) < 32 or ord(char) == 127 for char in value) or
                    (key == "username" and ":" in value)):
                raise ProxyError(f"{key}: ange giltig webbinloggning for Sweplayarr i tillaggets konfigurering, inte TV4-kontot.")
        username, password = options["username"], options["password"]
        fingerprint = options.get("certificate_sha256")
        if not isinstance(fingerprint, str):
            raise ProxyError("certificate_sha256: ange certifikatets SHA-256-fingeravtryck som text.")
        fingerprint = fingerprint.replace(":", "").strip().lower()
        if len(fingerprint) != 64 or any(char not in "0123456789abcdef" for char in fingerprint):
            raise ProxyError("certificate_sha256: ange endast de 64 hextecknen efter '=' i fingeravtrycket. Kolon ar tillatna.")
        authorization = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
        return cls(str(host), port, authorization, fingerprint)


def connect(settings):
    # Trust the exact certificate, not a public CA or an unchecked self-signed peer.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    connection = http.client.HTTPSConnection(settings.host, settings.port, timeout=60, context=context)
    try:
        connection.connect()
        certificate = connection.sock.getpeercert(binary_form=True)
        fingerprint = hashlib.sha256(certificate).hexdigest()
        if not hmac.compare_digest(fingerprint, settings.fingerprint):
            raise ProxyError("Servercertifikatet matchar inte. Verifiera SHA-256 pa LXC:n innan du andrar konfigureringen.")
    except Exception:
        connection.close()
        raise
    return connection


class ProxyServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, settings):
        self.settings = settings
        super().__init__(address, ProxyHandler)

    def verify_request(self, request, client_address):
        return client_address[0] == SUPERVISOR_IP

    def handle_error(self, request, client_address):
        logging.warning("Sweplayarr proxy: request handling failed")


class ProxyHandler(BaseHTTPRequestHandler):
    # Closing each response also supports upstream bodies without Content-Length.
    protocol_version = "HTTP/1.0"

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def log_message(self, format, *args):
        # Ingress URLs contain session secrets; never put request paths in logs.
        pass

    def send_error(self, code, message=None, explain=None):
        self.json_error(code, "Proxyforfragan kunde inte behandlas.")

    def json_error(self, status, message):
        body = json.dumps({"error": message}, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def proxy(self):
        try:
            path = urlsplit(self.path)
        except ValueError:
            self.json_error(400, "Ogiltig proxysokvag.")
            return
        if (path.scheme or path.netloc or path.fragment or not self.path.startswith("/") or
                not (path.path == "/" or path.path.startswith("/api/"))):
            self.json_error(404, "Sidan finns inte.")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) > 1:
            self.json_error(400, "Ogiltig request-kropp.")
            return
        try:
            length = int(lengths[0]) if lengths else 0
            if length < 0 or length > MAX_BODY:
                self.json_error(413, "Forfragan ar for stor.")
                return
            body = self.rfile.read(length)
            if len(body) != length:
                self.json_error(400, "Ofullstandig request-kropp.")
                return
        except (ValueError, OSError):
            self.json_error(400, "Request-kroppen kunde inte lasas.")
            return
        headers = {
            "Authorization": self.server.settings.authorization,
            "Connection": "close",
            "Content-Length": str(length),
        }
        for name in ("Accept", "Content-Type", "X-CSRF-Token"):
            if name in self.headers:
                headers[name] = self.headers[name]
        connection = None
        started = False
        try:
            connection = connect(self.server.settings)
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            if response.status == 401:
                raise ProxyError("Sweplayarr avvisade webbinloggningen. Kontrollera tillaggets anvandarnamn och losenord.")
            self.send_response(response.status)
            for name in ("Content-Type", "Content-Length", "Content-Encoding", "Cache-Control"):
                value = response.getheader(name)
                if value is not None:
                    self.send_header(name, value)
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            started = True
            if self.command != "HEAD":
                while data := response.read1(64 * 1024):
                    self.wfile.write(data)
        except (ProxyError, OSError, http.client.HTTPException) as error:
            logging.warning("Sweplayarr proxy: upstream connection failed")
            if not started:
                message = str(error) if isinstance(error, ProxyError) else "Sweplayarr kan inte nas. Kontrollera serveradress, natverk och LXC-tjansten."
                self.json_error(502, message)
        finally:
            if connection:
                connection.close()

    do_GET = proxy
    do_HEAD = proxy
    do_POST = proxy
    do_DELETE = proxy


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    logging.basicConfig(level=logging.INFO)
    try:
        options = json.loads(Path("/data/options.json").read_text())
        settings = Settings.load(options)
    except (OSError, ValueError, ProxyError) as error:
        message = str(error) if isinstance(error, ProxyError) else "Tillaggets konfigurering kunde inte lasas."
        logging.error("%s", message)
        raise SystemExit(1) from None
    options.clear()
    server = ProxyServer(("0.0.0.0", 8099), settings)
    logging.info("Sweplayarr proxy ready; only Home Assistant Supervisor may connect")
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
