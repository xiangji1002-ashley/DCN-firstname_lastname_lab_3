FROM python:3.11-slim

WORKDIR /app
COPY as_server.py .

# Persist records here (can be mounted as a volume)
VOLUME ["/data"]
ENV DB_PATH=/data/records.json
ENV PORT=53533

EXPOSE 53533/udp

CMD ["python", "as_server.py"]
