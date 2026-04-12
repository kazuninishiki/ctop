# PC Statistics Web App (ctop)

A Flask-based web application that serves real-time PC statistics via REST API and HTML dashboard.

## Features

- **PC Specs** - CPU cores, memory, OS version, uptime
- **GPU Specs** - NVIDIA GPU monitoring (memory, temperature, utilization)
- **Drive Specs** - Disk usage, partitions, I/O stats
- **Network Drives** - Mapped network drives on Windows

## Installation

```bash
# Clone or navigate to the project directory
cd ctop

# Install dependencies
pip install -r requirements.txt

# Run the application
python app.py
```

## Usage

Once running, visit:
- **Dashboard**: http://localhost:5000
- **PC Stats API**: http://localhost:5000/api/pc
- **GPU Stats API**: http://localhost:5000/api/gpu
- **Drive Stats API**: http://localhost:5000/api/drives
- **Network Drives API**: http://localhost:5000/api/network-drives

## Dependencies

```
flask>=2.0.0
psutil>=5.9.0
pynvml>=11.0.0
```

## License

MIT