# Parc eolien | Real-time NoSQL telemetry

Three simulated turbines publish wind speed, power and exported energy every second.
The French-language Streamlit dashboard shows turbine status, recent readings,
minute averages, power curves and daily production.

## Dashboard

The three gauges show current power output. The summary above them tracks exported energy, stored readings, incoming measurements and missing wind readings.

![Live turbine status and power gauges for T101, T102 and T103](docs/screenshots/overview.jpg)

The line chart shows how power changes over time. The bars compare each turbine's average power per unit of wind speed over the selected interval.

![Power in kilowatts over time and average kilowatts per metre per second by turbine](docs/screenshots/performance.jpg)

## Architecture

```mermaid
flowchart LR
    G[Three simulators] --> M[Mosquitto]
    M --> I[Validate and route]
    I --> R[Redis Streams x 3]
    R --> S[Storage worker]
    S --> DB[(MongoDB)]
    DB --> D[Streamlit + Plotly]
    DB --> C[CSV and analytics]
```

## Run locally

Use Python 3.12 and Docker Desktop with Linux containers and Compose v2.
From the repository root in PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python run_all.py
```

Open [the dashboard](http://127.0.0.1:8501). Allow a few seconds for first readings.
The launcher uses an existing local MQTT broker on 1883 or starts Mosquitto
in Docker. Redis uses ports 6379 through 6381. MongoDB uses port 27018 to
coexist with a native MongoDB installation. Docker ports bind to loopback.

Stop the Python processes with Ctrl+C or run the following from a second
PowerShell window in the project folder. Stop containers separately.

```powershell
New-Item -ItemType File -Force logs/stop
docker compose --profile broker stop
```

Use Compose stop to preserve the containers and their anonymous volumes.
The optional launcher flag `--reset` deletes the project's pending queues and
drops the Docker database's measures collection. Back up before using it.

## Data and reliability

- MQTT topic per turbine, for example `wind/turbine/data/T101`. Local timestamps
  have millisecond precision. Non-finite readings become null.
- Each turbine has its own Redis queue. A single storage worker removes entries
  after a successful MongoDB upsert keyed by turbine, timestamp and row.
  MQTT uses QoS 0, so disconnected publishers may lose readings.
- This accelerated demo estimates energy using a 15-minute production interval
  per sample with a turbine-specific cap. Daily totals are simulated.
- Run `python queries.py` for four aggregations or `python export_csv.py`
  to overwrite measures.csv for Power BI. Use the virtual environment's Python.
- Check logs/ if a worker exits. Keep only one launcher running.

## Tests

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m unittest -v
```

Tests use in-memory Redis and MongoDB substitutes and Streamlit AppTest.
They cover malformed messages, replay after interrupted acknowledgement,
and rendering with a missing turbine.
