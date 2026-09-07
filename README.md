# RandomNumber_SE2

Kleine, zweiteilige Anwendung : Ein **Frontend**
(statisches HTML hinter Nginx) und ein **Backend** (Python/FastAPI), die im Cluster
über einen Kubernetes-Service miteinander sprechen. Ein Klick im Frontend erzeugt im
Backend eine Zufallszahl; jede erzeugte Zahl wird als Prometheus-Metrik exportiert und
in einem vorprovisionierten **Grafana**-Dashboard ausgewertet.

---

## 1. Architektur

```
        Browser
           │  NodePort 30081
           ▼
   ┌──────────────────┐   HTTP /api/random   ┌──────────────────┐
   │  frontend        │ ───────────────────► │  backend         │
   │  nginx:alpine    │   Service "backend"  │  FastAPI/uvicorn │
   │  index.html      │ ◄─────────────────── │  Port 8000       │
   └──────────────────┘      {"value": 42}   └────────┬─────────┘
                                                      │ /metrics
                                                      │ scrape (5s)
                                             ┌────────▼─────────┐
                                             │  prometheus      │
                                             │  ClusterIP :9090 │
                                             └────────┬─────────┘
                                                      │ Datasource
                                             ┌────────▼─────────┐
                                             │  grafana         │
                                             │  NodePort 30082  │
                                             └──────────────────┘
```

**Kommunikation der beiden Teile:** Das Frontend ruft im Browser `fetch("/api/random")`
auf. Nginx ist als Reverse-Proxy konfiguriert (`frontend/nginx.conf`) und leitet alles
unter `/api/` an `http://backend:8000/` weiter. `backend` ist der DNS-Name des
Kubernetes-Service aus `kubernetes-manifests/backend.yaml`; Cluster-DNS löst ihn auf die
Pod-IP auf. Der Browser spricht dadurch ausschließlich mit dem Frontend-Nginx — es gibt
keine CORS-Probleme und keine hartcodierte Backend-Adresse im Client.

### Komponenten

| Komponente | Technik | Image | Port / NodePort |
|---|---|---|---|
| `frontend` | Nginx + statisches HTML/JS | `ghcr.io/ernter4/rng-frontend:1.0.0` | 80 / **30081** |
| `backend`  | Python 3.12, FastAPI, uvicorn | `ghcr.io/ernter4/rng-backend:1.0.0` | 8000 / **30080** |
| `prometheus` | Prometheus 2.55.1 (CNCF) | `prom/prometheus:v2.55.1` | 9090 (ClusterIP) |
| `grafana` | Grafana 11.4.0 (CNCF) | `ghcr.io/ernter4/rng-grafana:1.0.0` | 3000 / **30082** |

### API des Backends

| Endpoint | Zweck |
|---|---|
| `GET /random` | Liefert `{"value": <int>, "min": <int>, "max": <int>}` |
| `GET /healthz` | Liveness-/Readiness-Probe |
| `GET /metrics` | Prometheus-Exposition (`rng_requests_total`, `rng_last_value`) |

---

## 2. Projektstruktur

```
RandomNumber_SE2/
├── backend/
│   ├── app.py                 # FastAPI-App, Zufallszahl + Prometheus-Metriken
│   ├── requirements.txt       # Abhängigkeiten, exakt gepinnt
│   └── Dockerfile
├── frontend/
│   ├── index.html             # Button -> fetch("/api/random")
│   ├── nginx.conf             # Reverse-Proxy /api/ -> backend:8000
│   └── Dockerfile
├── grafana/
│   ├── Dockerfile             # Grafana-Image mit vorprovisioniertem Dashboard
│   ├── provisioning/
│   │   ├── datasources/prometheus.yml
│   │   └── dashboards/dashboards.yml
│   └── dashboards/rng.json
├── kubernetes-manifests/
│   ├── backend.yaml           # Deployment + Service (NodePort 30080)
│   ├── frontend.yaml          # Deployment + Service (NodePort 30081)
│   ├── prometheus.yaml        # ConfigMap + Deployment + Service (ClusterIP)
│   └── grafana.yaml           # Deployment + Service (NodePort 30082)
├── build-push.sh              # Build & Push aller Images
└── README.md
```

---

## 3. Starten

### Voraussetzungen

* Docker
* Ein laufender Kubernetes-Cluster und ein `kubectl`, dessen Kontext darauf zeigt
* Zugriff auf die GitHub Container Registry (`ghcr.io`), um die Images zu pushen und zu ziehen

### Schritt 1 — Images bauen und pushen

Im Projektroot:

```sh
docker login ghcr.io -u <github-user>
./build-push.sh            # baut Version 1.0.0
./build-push.sh 1.1.0      # optional: andere Version
```

Das Skript baut `rng-backend`, `rng-frontend` und `rng-grafana`, taggt sie mit der
übergebenen Version und pusht sie nach `ghcr.io/ernter4/`. Der Cluster zieht die
Images anschließend aus der Registry — die Tags in den Manifesten müssen also zu der
gebauten Version passen.

### Schritt 2 — Im Cluster ausrollen

```sh
kubectl apply -f kubernetes-manifests/
```

Das legt alle vier Deployments und Services an. Status prüfen:

```sh
kubectl get pods,svc
kubectl rollout status deployment/backend
kubectl rollout status deployment/frontend
```

### Schritt 3 — Aufrufen

Frontend, Backend und Grafana sind als `NodePort`-Services veröffentlicht, also über
die IP des Cluster-Nodes erreichbar (bei einem lokal laufenden Cluster in der Regel
`localhost`):

| Was | Port |
|---|---|
| Frontend (Button für die Zufallszahl) | **30081** |
| Backend direkt (`/random`) | **30080** |
| Grafana-Dashboard | **30082** |

Prometheus läuft bewusst nur als `ClusterIP`, ist also von außen nicht erreichbar.
Wer hineinschauen will, tunnelt kurz:

```sh
kubectl port-forward svc/prometheus 9090:9090
```

### Aufräumen

```sh
kubectl delete -f kubernetes-manifests/
```

---

## 4. Umsetzung der 12-Factor-App-Methodik

Nicht alle zwölf Faktoren sind für ein Projekt dieser Größe sinnvoll umsetzbar. Die
folgende Tabelle gibt den Überblick, darunter stehen die Details.

| # | Faktor | Status |
|---|---|---|
| I | Codebase | umgesetzt |
| II | Dependencies | umgesetzt |
| III | Config | umgesetzt |
| IV | Backing Services | teilweise |
| V | Build, Release, Run | umgesetzt |
| VI | Processes | umgesetzt |
| VII | Port Binding | umgesetzt |
| VIII | Concurrency | teilweise |
| IX | Disposability | umgesetzt |
| X | Dev/Prod Parity | umgesetzt |
| XI | Logs | umgesetzt |
| XII | Admin Processes | nicht umgesetzt |

### I. Codebase — *One codebase tracked in revision control, many deploys*

Das gesamte Projekt liegt in **einer** Git-Repository
(`https://github.com/mrvnbck/RandomNumber_SE2`) — Anwendungscode, Dockerfiles,
Kubernetes-Manifeste und Monitoring-Konfiguration. Es gibt keinen Code, der nur
lokal existiert.


### II. Dependencies — *Explicitly declare and isolate dependencies*

* Backend: `backend/requirements.txt` deklariert alle Abhängigkeiten mit **exakt
  gepinnten Versionen** (`fastapi==0.115.6`, `uvicorn==0.34.0`,
  `prometheus-client==0.21.1`). Kein `latest`, keine impliziten System-Pakete.
* Auch die Basis-Images sind gepinnt: `python:3.12-slim`, `nginx:alpine`,
  `grafana/grafana:11.4.0`, `prom/prometheus:v2.55.1`.
* Die Isolation übernimmt der Container: `pip install -r requirements.txt` läuft im
  Build, danach hängt der Prozess an nichts vom Host ab. Es wird nie auf ein global
  installiertes Paket der Maschine gehofft.

### III. Config — *Store config in the environment*

Alles, was sich zwischen Deploys unterscheiden kann, kommt aus Environment-Variablen —
nichts davon steht im Code.

| Variable | Komponente | Default | Bedeutung |
|---|---|---|---|
| `RNG_MIN` | backend | `1` | untere Grenze der Zufallszahl |
| `RNG_MAX` | backend | `100` | obere Grenze |
| `LOG_LEVEL` | backend | `INFO` | Log-Level |
| `PORT` | backend | `8000` | Bind-Port von uvicorn |
| `PROMETHEUS_URL` | grafana | `http://prometheus:9090` | Datasource-URL |
| `GF_AUTH_ANONYMOUS_ENABLED` u. a. | grafana | `true` | Grafana-Auth |

In `backend/app.py` geschieht das über `os.getenv(...)` mit sinnvollen Defaults, in
Kubernetes über den `env:`-Block der Deployments (`backend.yaml`, `grafana.yaml`).
Selbst die Grafana-Datasource ist nicht hartcodiert, sondern referenziert
`${PROMETHEUS_URL}` (`grafana/provisioning/datasources/prometheus.yml`). Dasselbe Image
kann damit ohne Rebuild gegen einen anderen Prometheus laufen.

### IV. Backing Services — *Treat backing services as attached resources* (teilweise)

Die Anwendung selbst braucht keine Datenbank, keinen Cache und keinen Message Broker —
die Zufallszahl wird zustandslos berechnet. Insofern ist der Faktor hier nur begrenzt
anwendbar.

Wo er greift, ist er umgesetzt: Prometheus ist für Grafana ein **angehängter
Dienst**, der ausschließlich über die Konfigurationsvariable `PROMETHEUS_URL`
adressiert wird. Er lässt sich austauschen, ohne ein Image neu zu bauen. Analog spricht
das Frontend das Backend nur über den Servicenamen `backend` an, nicht über eine
IP-Adresse.

### V. Build, release, run — *Strictly separate build and run stages*

Die drei Phasen sind sauber getrennt:

* **Build:** `build-push.sh` im Projektroot baut aus dem Quellcode unveränderliche
  Images und pusht sie versioniert in die GitHub Container Registry. In dieser Phase —
  und nur hier — wird Code kompiliert bzw. installiert.
* **Release:** Die Kubernetes-Manifeste kombinieren ein konkretes, unveränderliches
  Image-Tag (`ghcr.io/ernter4/rng-backend:1.0.0`) mit der Config des Ziel-Deployments
  (`env:`-Blöcke). Jedes Release ist damit eindeutig identifizierbar.
* **Run:** `kubectl apply -f kubernetes-manifests/` startet den Release im Cluster.
  Zur Laufzeit wird nichts mehr am Image geändert; ein Rollback ist ein erneutes
  `kubectl apply` mit dem vorherigen Tag.


### VI. Processes — *Execute the app as one or more stateless processes*

Backend und Frontend sind vollständig **zustandslos**. Das Backend hält keine Session,
keinen Cache und schreibt nichts auf Platte; jede Anfrage an `/random` ist unabhängig
von allen vorherigen. Das Frontend liefert nur statische Dateien aus.

Der einzige „Zustand" sind die Prometheus-Counter im Speicher — und genau deshalb
werden sie nach außen an Prometheus abgegeben statt im Prozess persistiert. Ein Pod
kann jederzeit neu gestartet werden, ohne dass Daten verloren gehen, die irgendwo
gebraucht würden.

### VII. Port binding — *Export services via port binding*

Jeder Teil exportiert seinen Dienst selbst über einen Port, ohne externen Application
Server:

* Backend: `uvicorn app:app --host 0.0.0.0 --port ${PORT}` bindet direkt auf Port 8000
  (`EXPOSE 8000` im Dockerfile).
* Frontend: Nginx bindet Port 80 (`EXPOSE 80`).

In Kubernetes werden diese Ports über `Service`-Objekte veröffentlicht:
`backend` (8000, NodePort 30080), `frontend` (80, NodePort 30081),
`grafana` (3000, NodePort 30082), `prometheus` (9090, ClusterIP). Über genau diese
Ports läuft auch die Kommunikation der Teile untereinander — das Frontend erreicht das
Backend als `backend:8000`, Prometheus scrapet dieselbe Adresse.

### VIII. Concurrency — *Scale out via the process model* (teilweise)

Die Voraussetzung ist geschaffen: Weil beide Teile zustandslos sind (Faktor VI) und
über Services adressiert werden (Faktor VII), skalieren sie horizontal durch weitere
Prozesse statt durch größere Prozesse:

```sh
kubectl scale deployment/backend --replicas=3
```

### IX. Disposability — *Maximize robustness with fast startup and graceful shutdown*

Beide Container starten in wenigen Sekunden: Das Backend lädt nur eine kleine
Python-Datei, das Frontend ist ein Nginx mit statischem HTML. Ein Rescheduling durch
Kubernetes kostet damit praktisch keine Ausfallzeit.

`readinessProbe` sorgt dafür, dass ein Pod erst Traffic bekommt, wenn er wirklich
antwortet (`/healthz` bzw. `/`), `livenessProbe` startet hängende Pods neu. 

### X. Dev/prod parity — *Keep development, staging, and production as similar as possible*

Jeder Deploy verwendet **dasselbe, unveränderliche Image** aus der Registry — es gibt
keinen separaten Dev-Build, keine abweichenden Abhängigkeiten und kein „läuft nur bei
mir". Der Unterschied zwischen zwei Umgebungen beschränkt sich auf
Environment-Variablen (Faktor III), die von außen gesetzt werden.

Auch die Adressierung ist überall identisch: Das Frontend spricht das Backend immer über
den Namen `backend` an, nie über eine umgebungsspezifische Adresse. Die `nginx.conf`
muss zwischen Umgebungen deshalb nicht geändert werden.

### XI. Logs — *Treat logs as event streams*

Das Backend schreibt Logs ausschließlich nach **stdout**, in strukturiertem
JSON-Format, und kümmert sich nicht um Log-Dateien oder Rotation:

```python
logging.basicConfig(level=LOG_LEVEL, format='{"level":"...","time":"...","msg":"..."}')
```

Das Sammeln übernimmt die Umgebung — `kubectl logs deployment/backend` bzw. jeder
Log-Aggregator, der im Cluster läuft. Ergänzend wird der Ereignisstrom als Metrik
exportiert und über Prometheus/Grafana ausgewertet (siehe unten), sodass sich das
Verhalten der App über die Zeit beobachten lässt, ohne im Container nach Dateien zu
suchen.

### XII. Admin processes — nicht umgesetzt

Die Anwendung hat keine Datenbank und damit keine Migrationen, keine Seed-Skripte und
keine wiederkehrenden Wartungsaufgaben. Einmalige Admin-Prozesse (z. B. als
Kubernetes-`Job` im selben Image) wären der richtige Weg, sind hier aber mangels
Anwendungsfall bewusst nicht implementiert.

---

## 5. Eingesetzte CNCF-Technologien

### Prometheus — Metrikerfassung

**Wie:** Das Backend bindet `prometheus-client` ein und stellt unter `/metrics` einen
Exposition-Endpoint bereit (`app.mount("/metrics", make_asgi_app())`). Zwei Metriken
werden gepflegt:

| Metrik | Typ | Bedeutung |
|---|---|---|
| `rng_requests_total` | Counter | Anzahl aller erzeugten Zufallszahlen |
| `rng_last_value` | Gauge | zuletzt erzeugte Zufallszahl |

Prometheus läuft als eigenes Deployment im Cluster. Seine Scrape-Konfiguration liegt in
einer `ConfigMap` (`kubernetes-manifests/prometheus.yaml`) und wird als Datei in den
Container gemountet — der Job `backend` scrapet alle 5 Sekunden `backend:8000`, also
denselben Service, den auch das Frontend nutzt.

**Warum sinnvoll:** Ohne Metriken lässt sich von außen nicht beurteilen, ob die
Anwendung tatsächlich arbeitet — ein laufender Pod ist noch kein funktionierender
Dienst. Prometheus passt mit seinem Pull-Modell exakt zum Kubernetes-Betrieb: Es
scrapet über Service-DNS statt über Pod-IPs, die sich bei jedem Neustart ändern. Das
Backend muss dabei nicht wissen, wohin seine Metriken gehen — es exportiert nur, das
Monitoring holt ab. Damit bleibt das Sammeln Aufgabe der Umgebung, genau wie bei den
Logs (Faktor XI).

### Grafana — Visualisierung

**Wie:** Grafana läuft als eigenes Deployment und liest ausschließlich aus Prometheus.
Datasource und Dashboard sind **ins Image provisioniert** (`grafana/Dockerfile` kopiert
`provisioning/` und `dashboards/`), es muss also nichts im UI geklickt werden — der
Cluster startet mit einem fertigen Dashboard. Die Datasource-URL kommt aus
`${PROMETHEUS_URL}` und bleibt damit konfigurierbar.

Das Dashboard `rng.json` (Refresh alle 5 s) zeigt drei Panels:

* **Zuletzt erzeugte Zufallszahl** — Zeitreihe von `rng_last_value`
* **Requests pro Sekunde** — `rate(rng_requests_total[1m])`
* **Requests gesamt** — `rng_requests_total`

Anonymer Zugriff ist für die Demo aktiviert (`GF_AUTH_ANONYMOUS_ENABLED=true`,
`GF_AUTH_DISABLE_LOGIN_FORM=true`), damit das Dashboard ohne Login erreichbar ist.

**Warum sinnvoll:** Prometheus speichert Zeitreihen, beantwortet aber keine Fragen auf
einen Blick. Grafana macht das Verhalten der App unmittelbar sichtbar: Jeder Klick im
Frontend erscheint innerhalb von Sekunden als Ausschlag im Dashboard. Damit wird der
Datenweg Frontend → Backend → Prometheus → Grafana überprüfbar, ohne einen einzigen
`kubectl logs`-Aufruf — das ist gleichzeitig der einfachste Funktionsnachweis für die
Kommunikation der beiden Anwendungsteile. Dass Datasource und Dashboard als Code im
Repository liegen und mit ins Image gebaut werden, hält die Observability-Konfiguration
in derselben versionierten Codebase wie die Anwendung (Faktor I) und reproduzierbar
(Faktor X).

