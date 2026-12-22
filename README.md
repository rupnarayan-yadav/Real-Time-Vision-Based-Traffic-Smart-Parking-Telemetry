# Real-Time Vision-Based Traffic & Smart Parking Telemetry

Monorepo for a multi-camera traffic and smart-parking telemetry system. The
Docker Compose stack runs Kafka, Redis, PostgreSQL, a Python CV/mock worker, a
Spring Boot API/WebSocket consumer, and a React dashboard.

## Current capabilities

- Kafka in single-node KRaft mode, Redis, and PostgreSQL through Docker Compose.
- A multi-camera Python worker using YOLOv8 tracking, normalized polygon ROIs,
  frame skipping, and debounced parking-slot state changes.
- No-parking dwell-time violation events and per-camera congestion metrics.
- `USE_MOCK_STREAM=true` publishes synthetic detections, slot transitions,
  congestion, and dwell violations without downloading or running YOLO.
- Synthetic MP4 feed generator for exercising video ingestion.
- Spring Boot consumes the three Kafka topics, caches live state and event
  deduplication in Redis, and persists parking transitions and violations in
  PostgreSQL.
- REST endpoints hydrate the dashboard and STOMP over WebSocket broadcasts
  live events to the React client.
- React dashboard shows parking occupancy, congestion history, alerts, and
  WebSocket status.

## Run infrastructure and mock event producer (Windows PowerShell)

From the repository root, start the full stack:

```powershell
docker compose up --build --detach
docker compose ps
Start-Process http://localhost:5173
```

The dashboard is at `http://localhost:5173`. The API is at
`http://localhost:8081/api/v1`; its host port defaults to 8081 to avoid
colliding with a local service on 8080. The mock producer is enabled by default
and publishes events every 1–2 seconds. Kafka, Redis, and PostgreSQL are
available to host tools at `localhost:29092`, `localhost:6379`, and
`localhost:5433`, respectively. PostgreSQL uses port 5433 to avoid colliding
with a local PostgreSQL installation.

The local demo database defaults to `telemetry` / `telemetry`. To use an
environment file, copy `.env.example` to `.env` and adjust the host ports or
local-only settings before starting. Do not use the example credentials outside
local development.

Check the API and seeded configuration:

```powershell
Invoke-RestMethod http://localhost:8081/api/v1/health
Invoke-RestMethod http://localhost:8081/api/v1/cameras
Invoke-RestMethod http://localhost:8081/api/v1/state/live
Invoke-RestMethod http://localhost:8081/api/v1/violations
```

Watch service logs:

```powershell
docker compose logs --follow telemetry-backend
docker compose logs --follow dashboard
docker compose logs --follow cv-worker
```

Read the generated Kafka events in another PowerShell window:

```powershell
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh `
  --bootstrap-server localhost:9092 `
  --topic parking.slot.events `
  --from-beginning
```

Replace the topic with `traffic.congestion.metrics` or `parking.violations` to
inspect those event streams. The first mock violation is emitted after the
configured dwell threshold.

Stop the services while preserving local data:

```powershell
docker compose down
```

To remove the persisted Kafka, Redis, and PostgreSQL data as well, run
`docker compose down --volumes`.

## Run the worker directly on Windows

Start Kafka first with `docker compose up --detach kafka`. Then use Python 3.13:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r services\cv-worker\requirements.txt
$env:KAFKA_BOOTSTRAP_SERVERS = "localhost:29092"
$env:USE_MOCK_STREAM = "true"
python services\cv-worker\main.py
```

Press Ctrl+C to stop. When running directly, the worker defaults to
`services/cv-worker/config/zones.json`.

## Run YOLO on video feeds

Generate two synthetic MP4 feeds or copy your recordings into `sample-videos`:

```powershell
python sample-videos\generate_mock_stream.py
```

The generated clips are intentionally not committed. Update the normalized
polygon coordinates and video names in
`services/cv-worker/config/zones.json` to match your camera views. Then set
`USE_MOCK_STREAM=false` in `.env` and start/recreate the worker:

```powershell
docker compose up --build --detach
docker compose logs --follow cv-worker
```

The Docker image installs CPU-only PyTorch wheels to keep the local inference
image smaller and avoids requiring an NVIDIA runtime. The container downloads
`yolov8n.pt` on first real-inference startup. Set `MODEL_PATH` to a local model
path if you want to supply weights yourself.
`FRAME_SKIP` controls inference sampling; `DEBOUNCE_CHECKS` must be at least 4,
and `VIOLATION_THRESHOLD_SEC` controls the no-parking dwell threshold.

## Validate the services

```powershell
python -m unittest discover -s services\cv-worker\tests
python -m compileall -q services\cv-worker sample-videos
docker compose config
```

Backend: `mvn test` from `services/telemetry-backend`. Dashboard:
`npm ci; npm run build` from `services/dashboard`.

## Event topics

| Topic | Event types |
| --- | --- |
| `parking.slot.events` | `SLOT_STATE_CHANGED`, `VEHICLE_DETECTED` |
| `traffic.congestion.metrics` | `CONGESTION_METRIC` |
| `parking.violations` | `VIOLATION_DETECTED` |

Events include a UUID `event_id`, `camera_id`, and UTC ISO-8601 `timestamp`.
The database schema is initialized from `infra/init.sql` when PostgreSQL first
creates its data volume.
