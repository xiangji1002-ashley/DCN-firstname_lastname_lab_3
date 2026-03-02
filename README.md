# dns_app (Lab 3 - Application Layer, Problem 2)

This repo contains 3 components:

- **AS** (Authoritative Server): UDP DNS-like registration + query server (default UDP port **53533**)
- **FS** (Fibonacci Server): HTTP server (default port **9090**) that can register itself to AS, and answers `/fibonacci?number=X`
- **US** (User Server): HTTP server (default port **8080**) that resolves `hostname` via AS and then queries FS

## Folder structure
```
dns_app/
  AS/
  FS/
  US/
  deploy_dns.yml   # optional (extra credit)
```

---

## Local (Docker) quick start

### 1) Create a docker network
```bash
docker network create dcn-net
```

### 2) Build images
From `dns_app/AS`:
```bash
docker build -t dcn/as:latest .
```

From `dns_app/FS`:
```bash
docker build -t dcn/fs:latest .
```

From `dns_app/US`:
```bash
docker build -t dcn/us:latest .
```

### 3) Run containers (same network)
```bash
# AS (UDP 53533)
docker run --rm --network dcn-net --name as -p 53533:53533/udp dcn/as:latest

# FS (HTTP 9090)
docker run --rm --network dcn-net --name fs -p 9090:9090 dcn/fs:latest

# US (HTTP 8080)
docker run --rm --network dcn-net --name us -p 8080:8080 dcn/us:latest
```

### 4) Get FS container IP
In another terminal:
```bash
docker inspect dcn-net | grep -A3 '"Name": "fs"' -n
```

Or:
```bash
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' fs
```

Assume it prints `172.18.0.2` (example).

### 5) Register FS in AS
```bash
curl -X PUT http://localhost:9090/register \
  -H 'Content-Type: application/json' \
  -d '{"hostname":"fibonacci.com","ip":"172.18.0.2","as_ip":"as","as_port":"53533"}'
```

### 6) Call US to get Fibonacci
```bash
curl "http://localhost:8080/fibonacci?hostname=fibonacci.com&fs_port=9090&number=10&as_ip=as&as_port=53533"
```

Expected output: `55`

---

## Notes on message formats (per lab spec)

**Registration (FS -> AS, UDP):**
```
TYPE=A
NAME=fibonacci.com VALUE=IP_ADDRESS TTL=10
```

**Query (US -> AS, UDP):**
```
TYPE=A
NAME=fibonacci.com
```

**Query response (AS -> US, UDP):**
```
TYPE=A
NAME=fibonacci.com VALUE=IP_ADDRESS TTL=10
```

---

## Extra credit (Kubernetes)

`deploy_dns.yml` is provided as a single-file deployment+services example with NodePorts:
- AS: 30001 (UDP)
- FS: 30002 (TCP)
- US: 30003 (TCP)

You MUST edit the image names in `deploy_dns.yml` to match your container registry.
