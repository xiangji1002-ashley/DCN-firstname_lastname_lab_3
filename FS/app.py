from flask import Flask, request, Response, jsonify
import socket
import os

app = Flask(__name__)

DEFAULT_TTL = int(os.getenv("DEFAULT_TTL", "10"))
UDP_TIMEOUT_SEC = float(os.getenv("UDP_TIMEOUT_SEC", "2.0"))

def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a

@app.route("/register", methods=["PUT"])
def register():
    if not request.is_json:
        return Response("Body must be JSON\n", status=400)

    body = request.get_json(silent=True) or {}
    hostname = body.get("hostname")
    ip = body.get("ip")
    as_ip = body.get("as_ip")
    as_port = body.get("as_port")
    ttl = body.get("ttl", DEFAULT_TTL)

    missing = [k for k, v in [("hostname", hostname), ("ip", ip), ("as_ip", as_ip), ("as_port", as_port)] if not v]
    if missing:
        return Response(f"Missing field(s) in JSON body: {', '.join(missing)}\n", status=400)

    try:
        as_port = int(as_port)
        ttl = int(ttl)
    except Exception:
        return Response("as_port and ttl must be integers\n", status=400)

    msg = f"TYPE=A\nNAME={hostname} VALUE={ip} TTL={ttl}\n"

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(UDP_TIMEOUT_SEC)
    try:
        sock.sendto(msg.encode("utf-8"), (as_ip, as_port))
        # Wait for ack (optional but useful to confirm registration)
        data, _ = sock.recvfrom(4096)
        ack = data.decode("utf-8", errors="replace").strip()
        if ack.upper().startswith("ERROR"):
            return Response(f"Registration failed: {ack}\n", status=502)
    except socket.timeout:
        return Response("Registration timed out (no response from AS)\n", status=504)
    except Exception as e:
        return Response(f"Registration failed: {e}\n", status=502)
    finally:
        sock.close()

    return Response("Registered\n", status=201, mimetype="text/plain")

@app.route("/fibonacci", methods=["GET"])
def fibonacci():
    number_s = request.args.get("number", default=None, type=str)
    if number_s is None:
        return Response("Missing query parameter: number\n", status=400)

    try:
        n = int(number_s)
    except Exception:
        return Response("number must be an integer\n", status=400)

    if n < 0:
        return Response("number must be >= 0\n", status=400)

    max_n = int(os.getenv("MAX_N", "10000"))
    if n > max_n:
        return Response(f"number too large (max {max_n})\n", status=400)

    return Response(str(fib(n)) + "\n", status=200, mimetype="text/plain")

@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify(status="ok")

if __name__ == "__main__":
    port = int(os.getenv("PORT", "9090"))
    app.run(host="0.0.0.0", port=port)
