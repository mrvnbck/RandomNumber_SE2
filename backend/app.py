import logging
import os
import random

from fastapi import FastAPI
from prometheus_client import Counter, Gauge, make_asgi_app

# --- 12-Factor III: Config kommt ausschliesslich aus Environment-Variablen ---
RNG_MIN = int(os.getenv("RNG_MIN", "1"))
RNG_MAX = int(os.getenv("RNG_MAX", "100"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# --- 12-Factor XI: Logs sind ein Event-Stream auf stdout ---
logging.basicConfig(
    level=LOG_LEVEL,
    format='{"level":"%(levelname)s","time":"%(asctime)s","msg":"%(message)s"}',
)
log = logging.getLogger("rng")

REQUESTS = Counter("rng_requests_total", "Anzahl erzeugter Zufallszahlen")
LAST_VALUE = Gauge("rng_last_value", "Zuletzt erzeugte Zufallszahl")

app = FastAPI(title="Random Number Backend")
app.mount("/metrics", make_asgi_app())  # Prometheus-Endpoint (CNCF)


@app.get("/random")
def get_random():
    value = random.randint(RNG_MIN, RNG_MAX)
    REQUESTS.inc()
    LAST_VALUE.set(value)
    log.info("random number generated: %s", value)
    return {"value": value, "min": RNG_MIN, "max": RNG_MAX}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
