# 🚀 ARM64-Native NVIDIA GPU Monitoring Stack

A lightweight, high-performance monitoring stack designed specifically for **ARM64** (aarch64) environments (such as AWS Graviton, Apple Silicon, or Raspberry Pi) where standard x86_64 Docker images for NVIDIA DCGM fail due to architecture mismatch.

## 🌟 The Problem: The "Exec Format Error"
Most standard GPU monitoring stacks (like `dcgm-exporter`) rely on x86_64 Docker images. When running on ARM64 architecture, these containers fail immediately with:
`exec error: Exec format error`

## 💡 The Solution: A Hybrid Pull-Model Architecture
Instead of struggling with incompatible container images, this project implements a **Hybrid Deployment**:
1.  **Containerized Core**: Prometheus and Grafana run in Docker for easy management.
2.  **Native Python Exporter**: A custom, lightweight `nvidia_exporter.py` runs directly on the host OS. This ensures it has native, unhindered access to the NVIDIA drivers and `nvidia-smi` without architecture conflicts.

## 🏗️ Architecture Overview

The stack uses a **Pull Model** for data collection:

1.  **NVIDIA GPU** $\to$ `nvidia-smi` (Host)
2.  **`nvidia_exporter.py` (Host)**: Scrapes `nvidia-smi` and serves metrics at `:9400/metrics`
3.  **Prometheus (Docker)**: Scrapes the host exporter every 15 seconds.
4.  **Grafana (Docker)**: Visualizes the time-series data from Prometheus.

### 🛠️ Components

| Component | Running On | Purpose |
| :--- | :--- | :--- |
| **Prometheus** | Docker | Time-series database & Scraper |
| **Grafana** | Docker | Visualization Dashboard |
| **Node Exporter** | Docker | OS Metrics (CPU, RAM, Disk) |
| **NVIDIA Exporter** | **Local OS** | GPU Metrics (Temp, Util, Mem) |

## 🚀 Getting Started

### Prerequisites
*   Ubuntu (preferably ARM64)
*   NVIDIA Drivers & `nvidia-smi` installed
*   Docker & Docker Compose

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/YOUR_USERNAME/arm64-gpu-monitoring.git
   cd arm64-gpu-monitoring
   ```

2. **Run the custom exporter on your host**
   ```bash
   # Run it in the background
   python3 nvidia_exporter.py &
   ```

3. **Launch the monitoring stack**
   ```bash
   docker compose up -d
   ```

4. **Access the Dashboard**
   *   **Grafana**: `http://localhost:3000` (Default: admin/admin)
   *   **Prometheus**: `http://localhost:9090`

## 📊 Dashboard Setup (Grafana)
To see your GPU metrics:
1. Add **Prometheus** as a Data Source (`http://prometheus:9090`).
2. Import the **Node Exporter Full** dashboard (ID: `1860`).
3. (Optional) Create a custom panel using the following metrics:
   * `nvidia_gpu_utilization`
   * `nvidia_gpu_temperature`
   * `nvidia_gpu_memory_used_mib`

## 📜 License
MIT
