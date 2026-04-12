# PC Statistics Web App (ctop)

A Flask-based web application that serves real-time PC statistics via REST API and HTML dashboard with live gauges.

## Overview

This application monitors and exposes system information including:
- **PC Specs** - CPU, memory, OS details, uptime
- **GPU Specs** - NVIDIA GPU monitoring via NVML with utilization gauges
- **Temperatures** - CPU/GPU temps from LibreHardwareMonitor or OpenHardwareMonitor
- **Drive Specs** - Disk usage, partitions, I/O stats (local drives only)
- **Network Drives** - Mapped network drives on Windows

## Architecture

```
┌─────────────────────────────────────┐
│         Flask Web Server            │
├─────────────────────────────────────┤
│  ┌───────────────────────────────┐  │
│  │   Data Collection Layer     │  │
│  ├──────────┬──────────┬───────┤  │
│  │ psutil   │ pynvml   │winreg │  │
│  │ (general)│ (NVIDIA) │(Windows)│
│  └──────────┴──────────┴───────┘  │
├─────────────────────────────────────┤
│         API Endpoints               │
│  - /api/pc                         │
│  - /api/gpu                        │
│  - /api/temperatures               │
│  - /api/drives                     │
│  - /api/network-drives             │
└─────────────────────────────────────┘
```

## Dependencies

- Python >= 3.7
- Flask >= 2.0.0
- psutil >= 5.9.0
- pynvml >= 11.0.0
- requests >= 2.28.0
- Windows 11 (tested)

## Installation

```bash
pip install -r requirements.txt
python app.py
```

## Configuration

Create or edit `config.ini` to customize drive visibility:

```ini
[drives]
# Drive letters to hide from the dashboard (comma-separated)
hide_drives=D,E,F
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `/` | HTML dashboard with live updates |
| `/api/pc` | PC specs and memory utilization |
| `/api/gpu` | NVIDIA GPU specs, memory, power, utilization gauges |
| `/api/temperatures` | CPU/GPU temperatures from OHM/LHM and NVML |
| `/api/drives` | Disk drive information (local drives only) |
| `/api/network-drives` | Connected network drives with UNC paths |

## Temperature Sources

| Source | Port | CPU Temps | GPU Temps |
|--------|------|-----------|-----------|
| LibreHardwareMonitor | 8085 | ✅ Yes | ✅ Excellent |
| OpenHardwareMonitor | 8086 | ⚠️ Limited | ✅ Excellent |
| NVML (NVIDIA) | N/A | ❌ No | ✅ Best |

## License

MIT