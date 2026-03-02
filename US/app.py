from flask import Flask, request, Response
import socket
import requests
import os

app = Flask(__name__)

DEFAULT_DNS_TIMEOUT_SEC = float(os.getenv("DNS_TIMEOUT_SEC", "2.0"))

def _require_param(name: str):
    v = request.args.get(name, default=None, type=str)
    if v is None or v == "":
        raise KeyError(name)
    return v

def _parse_int(name: str, value: str) -> int:
    try:
        return int(value)
    except Exception:
        raise ValueError(f"{name} must be an integer")

def _dns_query(as_host: str, as_port: int, hostname: str, qtype: str = "A") -> dict:
    msg = f"TYPE={qtype}\nNAME={hostname}\n"
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(DEFAULT_DNS_TIMEOUT_SEC)
    try:
        sock.sendto(msg.encode("utf-8"), (as_host, as_port))
        data, _ = sock.recvfrom(4096)
    finally:
        sock.close()

    text = data.decode("utf-8", errors="replace").strip()
    if not text:
        return {"error": "empty_response"}

    if text.startswith("ERROR=") or text.upper().startswith("NOTFOUND"):
        return {"error": text}

    # Parse key=value tokens across lines/spaces
    tokens = []
    for line in text.splitlines():
        tokens.extend(line.strip().split())
    kv = {}
    for tok in tokens:
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip().upper()] = v.strip()
    return kv

@app.route("/fibonacci", methods=["GET"])
def fibonacci_proxy():
    try:
        hostname = _require_param("hostname")
        fs_port_s = _require_param("fs_port")
        number_s = _require_param("number")
        as_host = _require_param("as_ip")
        as_port_s = _require_param("as_port")
    except KeyError:
        return Response("Missing required query parameter(s). Required: hostname, fs_port, number, as_ip, as_port\n", status=400)

    try:
        fs_port = _parse_int("fs_port", fs_port_s)
        as_port = _parse_int("as_port", as_port_s)
        number = _parse_int("number", number_s)
    except ValueError as e:
        return Response(str(e) + "\n", status=400)

    # DNS lookup
    try:
        ans = _dns_query(as_host, as_port, hostname, qtype="A")
    except socket.timeout:
        return Response("DNS query timed out\n", status=504)
    except Exception as e:
        return Response(f"DNS query failed: {e}\n", status=502)

    if "ERROR" in ans or "error" in ans:
        return Response(f"DNS record not found for {hostname}\n", status=404)

    ip = ans.get("VALUE") or ans.get("IP")
    if not ip:
        return Response("Malformed DNS response (missing VALUE)\n", status=502)

    # Query Fibonacci server
    url = f"http://{ip}:{fs_port}/fibonacci"
    try:
        r = requests.get(url, params={"number": str(number)}, timeout=5)
    except Exception as e:
        return Response(f"Failed to reach Fibonacci server: {e}\n", status=502)

    if r.status_code != 200:
        # Pass through error message
        return Response(r.text if r.text else "Upstream error\n", status=r.status_code)

    return Response(r.text.strip() + "\n", status=200, mimetype="text/plain")

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
