# ⚡ Workhorse

**Turn your room full of computers into a supercomputer.**

One laptop orchestrates an i7 GPU powerhouse and an army of i5 worker nodes — seamlessly.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Ubuntu%2026.04-orange.svg)](https://ubuntu.com/)

---

## What is Workhorse?

You have a laptop for everyday work. An i7 desktop with RTX 3090 sitting idle. Eight i5 machines from an old lab collecting dust.

**Workhorse connects them all into a distributed compute cluster.**

- **Heavy GPU rendering?** → Auto-routed to the RTX 3090
- **Parallel CPU batch jobs?** → Split across all 8 i5 workers
- **Everything in between?** → Smart scheduler decides

**No cloud bills. No setup hell. One command.**

---

## ⚡ One-Command Install

```bash
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash
```

The installer auto-detects your hardware and suggests the right component.

### Quick Mode (no prompts)

```bash
# Install as SubMaster (i7 + GPU)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role submaster

# Install as Worker (i5)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role worker

# Install as Master (Laptop)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role master
```

---

## ✨ Features

### 🎯 Core
- **3-Tier Architecture** — Master (Laptop) → SubMaster (i7+GPU) → Workers (i5×8)
- **GPU/CPU Auto-Routing** — GPU tasks to RTX, CPU tasks distributed to workers
- **Priority Queue** — High-priority jobs run first, background jobs wait
- **Job Dependencies** — Job B starts only after Job A completes

### 📊 Monitoring
- **Real-time Progress Tracking** — See exact percentage complete for every job
- **ETA Calculation** — Know when your render will finish
- **Prometheus Metrics** — Export to Grafana for beautiful dashboards
- **Structured Logging** — JSON logs, searchable with any log analyzer

### 🛡️ Reliability
- **Auto-Retry** — Failed tasks retry with exponential backoff (max 3 attempts)
- **Dead Letter Queue** — Permanently failed jobs saved for inspection
- **SQLite Persistence** — Queue survives crashes and reboots
- **Worker Heartbeat** — Auto-detect offline workers, reassign tasks
- **Wake Lock** — Machines won't sleep while tasks are running

### 🔒 Security
- **JWT Authentication** — Secure dashboard login
- **mTLS Support** — Encrypted communication between all nodes
- **Role-Based Access** — Admin vs user permissions

### 🎨 Developer Experience
- **Web Dashboard** — Dark-themed, real-time, mobile-friendly
- **CLI Tool** — For terminal lovers
- **Auto-Discovery** — Finds all cluster nodes on your network automatically

### 🏭 Production Ready
- **GPU Memory Pool** — Best-fit allocation, zero VRAM fragmentation
- **Systemd Services** — Auto-start on boot, auto-restart on crash
- **CI/CD Pipeline** — GitHub Actions: test, lint, security audit
- **Unit Tests** — Comprehensive test coverage

---

## 🚀 Quick Start

### Prerequisites
- All machines: Ubuntu 26.04 LTS
- i7 Desktop: NVIDIA GPU with drivers
- Network: All machines on same subnet, i7 has static IP `192.168.1.100`

### Manual Setup

```bash
# On i7 Desktop (SubMaster)
cd ~/workhorse/submaster && bash setup_i7.sh

# On each i5 Desktop (Worker)
cd ~/workhorse/worker && bash setup_i5.sh

# On Laptop (Master)
cd ~/workhorse/master && bash setup_laptop.sh
```

Open `http://localhost:5000` — Done!

---

## 🏗️ Architecture

```
LAPTOP (Master)                i7 + RTX 3090 (SubMaster)
+------------------+           +--------------------------+
|  Flask :5000     |---LAN--->|  Queue + Scheduler :9000 |
|  Web Dashboard   |           |  GPU Memory Pool         |
+------------------+           +------+--------+----------+
                                      | WiFi   | WiFi
                               +------+        +------+
                               v                      v
                         +----------+          +----------+
                         | i5 #1    |   ...    | i5 #8    |
                         | :9001    |          | :9001    |
                         +----------+          +----------+
```

### How It Works
1. **Submit** — You submit a job via Web UI or CLI
2. **Queue** — Job enters priority queue, waits for resources
3. **Schedule** — GPU jobs go to RTX 3090, CPU jobs split across i5 workers
4. **Execute** — Workers process sub-tasks with real-time progress
5. **Complete** — Results saved, dashboard updates automatically

---

## 🎮 Supported Workloads

| Category | Examples | GPU | Split |
|----------|----------|-----|-------|
| 3D Rendering | Blender, Houdini | ✅ | ✅ |
| ML Training | PyTorch, TensorFlow | ✅ | ✅ |
| Video Encoding | FFmpeg (NVENC) | ✅ | ✅ |
| Data Processing | Python, Pandas, NumPy | ❌ | ✅ |
| Simulations | MATLAB, OpenFOAM | ❌ | ✅ |
| Compilation | C++, Rust, AOSP | ❌ | ✅ |

---

## 🚦 Supported GPUs

| GPU | VRAM | Status |
|-----|------|--------|
| RTX 3090 | 24 GB | ✅ Full Support |
| RTX 4090 | 24 GB | ✅ Full Support |
| RTX A6000 | 48 GB | ✅ Full Support |
| A100 | 80 GB | ✅ Full Support |
| H100 | 80 GB | ✅ Full Support |

---

## 📚 Documentation

- [Setup Guide](docs/SETUP.md) — Complete installation walkthrough
- [Contributing](CONTRIBUTING.md) — How to contribute

---

## 🤝 Contributing

```bash
git clone https://github.com/Ariehant/workhorse.git
cd workhorse
pip install -r requirements.txt
pytest tests/ -v
```

---

## 📄 License

MIT License — Copyright (c) 2025 Ariehant. See [LICENSE](LICENSE) for details.

---

<div align="center">

Made with ❤️ for distributed computing

**One laptop. One GPU. Eight workers. Infinite possibilities.**

</div>
