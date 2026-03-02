import socket
import os
import json
from pathlib import Path
from typing import Dict

HOST = "0.0.0.0"
PORT = int(os.getenv("PORT", "53533"))
DB_PATH = Path(os.getenv("DB_PATH", "/data/records.json"))

def load_db() -> Dict[str, dict]:
    if DB_PATH.exists():
        try:
            return json.loads(DB_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_db(db: Dict[str, dict]) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.write_text(json.dumps(db, indent=2, sort_keys=True), encoding="utf-8")

def parse_kv_message(text: str) -> Dict[str, str]:
    # Accept tokens split by whitespace across lines, each token like KEY=VALUE
    kv: Dict[str, str] = {}
    for line in text.strip().splitlines():
        for tok in line.strip().split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                kv[k.strip().upper()] = v.strip()
    return kv

def build_record_response(name: str, record: dict) -> str:
    # Required format:
    # TYPE=A
    # NAME=fibonacci.com VALUE=IP_ADDRESS TTL=10
    t = record.get("TYPE", "A")
    v = record.get("VALUE", "")
    ttl = record.get("TTL", "10")
    return f"TYPE={t}\nNAME={name} VALUE={v} TTL={ttl}\n"

def main():
    db = load_db()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    print(f"[AS] Listening on UDP {HOST}:{PORT}, db={DB_PATH}")

    while True:
        data, addr = sock.recvfrom(4096)
        text = data.decode("utf-8", errors="replace").strip()
        kv = parse_kv_message(text)

        qtype = kv.get("TYPE")
        name = kv.get("NAME")

        if not qtype or not name:
            sock.sendto(b"ERROR=BAD_REQUEST\n", addr)
            continue

        # Registration if VALUE and TTL present
        if "VALUE" in kv and "TTL" in kv:
            record = {"TYPE": qtype, "VALUE": kv["VALUE"], "TTL": kv["TTL"]}
            db[name] = record
            try:
                save_db(db)
            except Exception:
                sock.sendto(b"ERROR=DB_WRITE_FAILED\n", addr)
                continue

            resp = build_record_response(name, record)
            sock.sendto(resp.encode("utf-8"), addr)
            continue

        # Otherwise, treat as query
        record = db.get(name)
        if not record:
            sock.sendto(b"NOTFOUND\n", addr)
            continue

        resp = build_record_response(name, record)
        sock.sendto(resp.encode("utf-8"), addr)

if __name__ == "__main__":
    main()
