# PC Statistics Web App (ctop)

A Flask-based web application that serves real-time PC statistics via REST API and HTML interface.

## Overview

This application monitors and exposes system information including:
- **PC Specs** - CPU, memory, OS details, uptime
- **GPU Specs** - NVIDIA GPU monitoring via NVML
- **Drive Specs** - Disk usage, partitions, I/O stats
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
│  - /api/drives                     │
│  - /api/network-drives             │
└─────────────────────────────────────┘
```

## Dependencies

- Python >= 3.7
- Flask >= 2.0.0
- psutil >= 5.9.0
- pynvml >= 11.0.0
- Windows 11 (tested)

## Installation

```bash
pip install -r requirements.txt
python app.py
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `/` | HTML dashboard |
| `/api/pc` | PC specs and details |
| `/api/gpu` | NVIDIA GPU specs and status |
| `/api/drives` | Disk drive information |
| `/api/network-drives` | Connected network drives |

## License

MIT