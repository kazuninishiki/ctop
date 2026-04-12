# PC Statistics Web App (ctop)

A Flask-based web application that serves real-time PC statistics via REST API and HTML dashboard.

## Features

- **PC Specs** - CPU cores, memory usage gauges, OS version, uptime
- **GPU Specs** - NVIDIA GPU monitoring (memory, utilization gauges, power)
- **Temperatures** - CPU and GPU temperatures from LibreHardwareMonitor or OpenHardwareMonitor
- **Drive Specs** - Disk usage, partitions, I/O stats (local drives only)
- **Network Drives** - Mapped network drives with UNC paths

## Installation

```bash
# Clone or navigate to the project directory
cd ctop

# Install dependencies
pip install -r requirements.txt

# Run LibreHardwareMonitor with Remote Web Server enabled (port 8085)

# Run the application
python app.py
```

## Usage

Once running, visit:
- **Dashboard**: http://localhost:18082
- **PC Stats API**: http://localhost:18082/api/pc
- **GPU Specs API**: http://localhost:18082/api/gpu
- **Temperatures API**: http://localhost:18082/api/temperatures
- **Drives API**: http://localhost:18082/api/drives
- **Network Drives API**: http://localhost:18082/api/network-drives

## Configuration

Edit `config.ini` to customize drive visibility:

```ini
[drives]
# Drive letters to hide from the dashboard (comma-separated)
hide_drives=D,E,F
```

Restart the Flask app after modifying the configuration.

## Dependencies

```
flask>=2.0.0
psutil>=5.9.0
pynvml>=11.0.0
requests>=2.28.0
```

## Version History

| Version | Date | Changes |
|---------|------|---------|
| v3.1.2 | 2026-04-12 | Updated viewport width (max-width: 1800px) |
| v3.1.1 | 2026-04-12 | Configurable drive hiding via config.ini |
| v3.0.9 | 2026-04-12 | Fixed network drives detection using psutil remote flag |
| v3.0.8 | 2026-04-12 | Swapped GPU Specs and Temperatures card positions |
| v3.0.7 | 2026-04-12 | Removed duplicate GPU temperature from GPU Specs card |
| v3.0.6 | 2026-04-12 | Fixed temperature card display, consolidated GPU temps |
| v3.0.5 | 2026-04-12 | Split drives into Local and Network cards |
| v3.0.4 | 2026-04-12 | Added temperature dashboard card with CPU/GPU temps |
| v3.0.3 | 2026-04-12 | Fixed LHM temperature sensor detection (□C encoding) |
| v3.0.2 | 2026-04-12 | Added LibreHardwareMonitor support as fallback |
| v3.0.1 | 2026-04-12 | Cleaned up test files, finalized temperature endpoint |

## License

MIT