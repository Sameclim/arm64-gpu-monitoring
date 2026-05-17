# GPU & System Monitoring Stack

A Docker Compose stack that collects Prometheus metrics from NVIDIA GPUs and system resources. Includes Prometheus for time-series storage, Grafana for dashboards, node-exporter for system metrics, and DCGM-exporter for GPU metrics.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        docker-compose                           │
├──────────────┬──────────────┬────────────────┬──────────────────┤
│  Prometheus  │   Grafana    │  node-exporter │ dcgm-export      │
│    :9090     │    :3000     │     :9100      │    :9400         │
│              │              │                │                  │
│ Scrapes all  │ Queries all  │ /proc, /sys,   │ nvidia-smi,      │
│ exporters:   │ dashboards   │ filesystem     │ NVML             │
│ · prometheus │              │                │                  │
│ · node-exp   │              │ Linux: CPU,    │ GPU: temp, power,│
│ · dcgm-exp   │              │  memory, disk, │  utilization,    │
│              │              │  network       │  clocks, etc.    │
└──────────────┴──────────────┴────────────────┴──────────────────┘
```

| Component | Image | Port | Purpose |
|---|---|---|---|
| **Prometheus** | `prom/prometheus` | 9090 | Scrapes metrics every 15s, stores time-series data |
| **Grafana** | `grafana/grafana` | 3000 | Visualises dashboards (admin/admin) |
| **node-exporter** | `prom/node-exporter` | 9100 | Exposes Linux host metrics (CPU, RAM, disk, network) |
| **dcgm-exporter** | `nvcr.io/nvidia/k8s/dcgm-exporter` | 9400 | Exposes NVIDIA GPU metrics via NVML API |

## Prerequisites

| Requirement | Command | Notes |
|---|---|---|
| GPU with NVIDIA driver ≥ 580 | `nvidia-smi` | Driver version must be listed in `NVIDIA_REQUIRE_CUDA` |
| NVIDIA Container Toolkit | `docker info \| grep -i runtime` | Must show `nvidia` runtime |
| Docker & Docker Compose | `docker compose version` | v2 (the `docker compose` subcommand) |
| Linux host | `uname` | DCGM exporter reads `/proc` and `/sys` on host |

## Quick Start

```bash
# 1. Clone the repository
git clone <repo-url>
cd gpu-monitoring-repo

# 2. Start all services
docker compose up -d

# 3. Verify every component is healthy
# — Prometheus health
curl -s http://localhost:9090/-/healthy

# — Grafana health
curl -s http://localhost:3000/api/health

# — node-exporter is live (first 3 lines)
curl -s http://localhost:9100/metrics | head -3

# — DCGM exporter is live (first 3 lines)
curl -s http://localhost:9400/metrics | head -3

# — Confirm all targets are UP in Prometheus
sleep 16
curl -s 'http://localhost:9090/api/v1/targets' \
  | python3 -c "import sys,json
for t in json.load(sys.stdin)['data']['activeTargets']:
    print(f\"{t['labels']['job']:20s} {t['health']}\")"

# — Query GPU utilization from Prometheus
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_UTIL'

# — Query GPU temperature from Prometheus
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_TEMP'

# — Query GPU power draw from Prometheus
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_POWER_USAGE'
```

Open Grafana at http://localhost:3000 (user: `admin`, password: `admin`) and add Prometheus as a data source pointing to `http://prometheus:9090`.

## Configuration

### Prometheus scrape config

File: `prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 15s          # how often to scrape each target
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'prometheus'      # self-monitoring
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'node_exporter'   # host Linux metrics
    static_configs:
      - targets: ['node-exporter:9100']

  - job_name: 'dcgm_exporter'   # NVIDIA GPU metrics
    static_configs:
      - targets: ['dcgm-exporter:9400']
```

To apply changes without rebuilding, reload Prometheus:

```bash
# Option 1 — HTTP reload endpoint (enabled via --web.enable-lifecycle)
curl -s -X POST http://localhost:9090/-/reload

# Option 2 — SIGHUP to the container
docker exec prometheus kill -HUP 1

# Option 3 — Restart the container
docker compose restart prometheus
```

### Adding new targets

Add a new `scrape_config` block in `prometheus/prometheus.yml`:

```yaml
  - job_name: 'my-custom-exporter'
    static_configs:
      - targets: ['my-exporter:8125']
```

## Runtime behaviour note

The dcgm-exporter service uses `runtime: nvidia`. This causes the NVIDIA Container Toolkit to auto-mount the following into the container — **no manual volume mounts are needed**:

| What | Mounted by | Where inside container |
|---|---|---|
| `nvidia-smi` binary | nvidia runtime | `/usr/bin/nvidia-smi` |
| NVML / libdcgm libraries | nvidia runtime | `/usr/lib/aarch64-linux-gnu/` |
| `/dev/nvidia*` device nodes | nvidia runtime | `/dev/nvidia*` |
| `/dev/nvidia-uvm*` | nvidia runtime | `/dev/nvidia-uvm*` |

The only service-level settings required are:
- `NVIDIA_VISIBLE_DEVICES=all` — expose all GPUs
- `NVIDIA_DRIVER_CAPABILITIES=all` — enable all driver features DCGM needs
- `cap_add: SYS_ADMIN` — allows DCGM to read low-level kernel counters

## Stopping

```bash
docker compose down          # removes containers, networks; keeps volumes
docker compose down -v       # also removes named volumes
```

## Troubleshooting

| Symptom | Check |
|---|---|
| `dcgm-exporter` container exits / crashes | `docker logs dcgm-exporter`; verify `runtime: nvidia` and `nvidia-ctk cli device list` works |
| Target `DOWN` in Prometheus targets page | `curl -s http://localhost:9400/metrics`; confirm port isn't already in use |
| Grafana can't connect to Prometheus | Add datasource URL `http://prometheus:9090` (Docker internal DNS), not `localhost` |

## Test Command Reference

### Health checks

```bash
# Prometheus — HTTP health
curl -s http://localhost:9090/-/healthy          # expects: "Prometheus Server is Healthy."

# Grafana — HTTP health
curl -s http://localhost:3000/api/health          # expects: {"database":"ok",...}

# node-exporter — metrics endpoint (quick smoke test)
curl -s http://localhost:9100/metrics | head -5

# dcgm-exporter — metrics endpoint (quick smoke test)
curl -s http://localhost:9400/metrics | head -5
```

### Target health in Prometheus

```bash
# List every scrape target and its status (UP / DOWN)
sleep 16
curl -s 'http://localhost:9090/api/v1/targets' \
  | python3 -c "
import sys, json
data = json.load(sys.stdin)['data']['activeTargets']
for t in data:
    job = t['labels']['job']
    health = t['health']
    err  = t.get('lastError','')[:60]
    print(f'{job:20s}  {health:4s}  {err}')
"
```

### GPU metric queries

```bash
# GPU utilization (%)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_UTIL'

# GPU temperature (°C)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_TEMP'

# Power draw (W)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_POWER_USAGE'

# Power limit (W)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_POWER_LIMIT'

# Clock frequencies (MHz)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_SM_CLOCK'
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_MEMORY_CLOCK'

# Memory utilisation (%)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_MEM_COPY_UTIL'

# Encoder / Decoder utilisation (%)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_ENC_UTIL'
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_DEC_UTIL'

# NVLink bandwidth (counter, cumulative since boot)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_NVLINK_BANDWIDTH_TOTAL'

# PCIe replay counter
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_PCIE_REPLAY_COUNTER'

# XID errors
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_XID_ERRORS'

# Total energy consumption (millijoules since boot)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_TOTAL_ENERGY_CONSUMPTION'

# Fan speed (%)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_FAN_SPEED'

# Memory temperature (°C)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_MEMORY_TEMP'

# Memory used / total / free (MiB)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_FB_USED'
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_FB_TOTAL'
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_FB_FREE'

# GPU name (label to identify which GPU)
curl -s 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_NAME'
```

### CPU / host metric queries

```bash
# Host CPU utilisation (%)
curl -s 'http://localhost:9090/api/v1/query?query=100-(avg_over_time(node_cpu_seconds_total{mode="idle"}[5m])*100)'

# Host free memory (bytes)
curl -s 'http://localhost:9090/api/v1/query?query=node_memory_MemAvailable_bytes'

# Host CPU temperature (°C) — if sensors exist
curl -s 'http://localhost:9090/api/v1/query?query=node_hwmon_temp_celsius'

# Disk I/O by device (bytes written)
curl -s 'http://localhost:9090/api/v1/query?query=rate(node_disk_written_bytes_total[5m])'
```

### Container / resource checks

```bash
# List all containers and their status
docker compose ps

# View dcgm-exporter logs
docker logs dcgm-exporter

# View Prometheus logs
docker logs prometheus

# Check that host GPU is accessible inside the container
docker exec dcgm-exporter /usr/bin/nvidia-smi -q | head -20

# Check dcgm-exporter process inside the container
docker exec dcgm-exporter ps aux | grep dcgm
```

### Grafana datasource setup

Visit **Configuration → Data Sources → Add data source → Prometheus** and enter:

- **URL:** `http://prometheus:9090`  (use Docker internal DNS, not `localhost`)
- Save & Test → "Data source is working"
