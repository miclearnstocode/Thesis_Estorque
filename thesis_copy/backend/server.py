"""Local peer endpoint for authenticated student grade lookups."""

import hashlib
import hmac
import json
import logging
from decimal import Decimal
from socket import SHUT_WR
from socketserver import BaseRequestHandler, ThreadingTCPServer
from threading import Thread
import socket

from backend.data.database import DatabaseHandler
from backend.startup_checks import check_database

logger = logging.getLogger(__name__)
MAX_REQUEST_BYTES = 16 * 1024
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 10


def read_json(sock, max_bytes):
    payload = bytearray()
    while chunk := sock.recv(4096):
        payload.extend(chunk)
        if len(payload) > max_bytes:
            raise ValueError("Message exceeds size limit")
    return json.loads(payload)


def json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def valid_password(password, legacy_password, password_hash):
    if not password_hash:
        return legacy_password is not None and hmac.compare_digest(
            password.encode(), legacy_password.encode()
        )

    # Support the self-describing PBKDF2 and scrypt formats used by Werkzeug.
    try:
        method, salt, expected = password_hash.split("$")
        scheme, *options = method.split(":")
        if scheme == "pbkdf2":
            algorithm, iterations = options
            actual = hashlib.pbkdf2_hmac(algorithm, password.encode(), salt.encode(), int(iterations))
        elif scheme == "scrypt":
            n, r, p = map(int, options)
            actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=n, r=r, p=p,
                                    maxmem=132 * n * r * p)
        else:
            return False
        return hmac.compare_digest(actual.hex(), expected)
    except (TypeError, ValueError, OverflowError):
        return False


class GradeRequestHandler(BaseRequestHandler):
    def handle(self):
        self.request.settimeout(TIMEOUT_SECONDS)
        try:
            request = read_json(self.request, MAX_REQUEST_BYTES)
            response = self.get_grades(request)
        except (UnicodeError, ValueError):
            response = {"status": "error", "message": "Invalid request"}
        except OSError:
            return
        except Exception:
            logger.exception("Grade request failed")
            response = {"status": "error", "message": "Could not load grades"}
        try:
            self.request.sendall(json.dumps(response, default=json_value).encode())
        except OSError:
            logger.debug("Client disconnected before receiving a response")

    @staticmethod
    def get_grades(request):
        if not isinstance(request, dict):
            raise ValueError("Request must be an object")
        if request.get("action") != "get_grades":
            return {"status": "error", "message": "Unsupported action"}
        data = request.get("data")
        if not isinstance(data, dict):
            raise ValueError("Request data must be an object")
        student_id = data.get("student_id")
        password = data.get("password")
        if not isinstance(student_id, str) or not isinstance(password, str) or not student_id.strip() or not password:
            raise ValueError("Student ID and password are required")
        student_id = student_id.strip()

        database = DatabaseHandler()
        try:
            database.cursor.execute(
                """
                SELECT login.PASSWORD, login.password_hash
                FROM studgrade_pass login
                JOIN student_information si ON si.ID_NO = login.ID_NO
                WHERE login.ID_NO = %s AND login.is_active = 1 AND si.is_active = 1
                """, (student_id,),
            )
            credentials = database.cursor.fetchone()
            if credentials is None or not valid_password(password, *credentials):
                return {"status": "error", "message": "Invalid student ID or password"}
            return {"status": "success", "data": database.get_grades(student_id)}
        finally:
            database.close_db_connection()


def send_request(target_host, target_port, action, data=None):
    try:
        with socket.create_connection((target_host, target_port), timeout=TIMEOUT_SECONDS) as client:
            client.sendall(json.dumps({"action": action, "data": data or {}}).encode())
            client.shutdown(SHUT_WR)
            return read_json(client, MAX_RESPONSE_BYTES)
    except (OSError, ValueError):
        return {"status": "error", "message": "Could not read a response from the server"}


class Peer:
    def __init__(self, host="127.0.0.1", port=65433, max_connections=100):
        self.host = host
        self.port = port
        self.max_connections = max_connections
        self.server = None
        self.server_thread = None

    def start_server(self):
        if self.server is not None:
            return
        check_database()
        server = ThreadingTCPServer((self.host, self.port), GradeRequestHandler, bind_and_activate=False)
        server.daemon_threads = True
        server.request_queue_size = self.max_connections
        try:
            server.server_bind()
            server.server_activate()
        except OSError:
            server.server_close()
            raise
        self.server = server
        self.port = server.server_address[1]
        self.server_thread = Thread(target=server.serve_forever, daemon=True)
        self.server_thread.start()

    send_request = staticmethod(send_request)

    def shutdown_server(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server_thread.join()
            self.server = None
            self.server_thread = None


def main():
    logging.basicConfig(level=logging.INFO)
    peer = Peer()
    peer.start_server()
    logger.info("Grade server listening on %s:%s", peer.host, peer.port)
    try:
        peer.server_thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        peer.shutdown_server()



if __name__ == "__main__":
    main()
