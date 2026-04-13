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

Edit `config.ini` to customize behavior:

```ini
[drives]
# Drive letters to hide from the dashboard (comma-separated)
hide_drives=D,E,F

[network]
# HTTP timeout for OHM/LHM API calls in seconds
http_timeout=5.0

[cache]
# Temperature data cache TTL in seconds
temperature_ttl=10
```

Restart the Flask app after modifying the configuration.

## Dependencies

```
flask>=2.0.0
psutil>=5.9.0
nvidia-ml-py>=11.0.0
requests>=2.28.0
pytest>=7.0.0
```

## Version History

| Version | Date | Changes |
|---------|------|---------|
| v3.2.0 | 2026-04-13 | Added logging, temperature caching, unit tests, and configurable timeouts/TTL |
| v3.1.3 | 2026-04-12 | Update markdown docs for v3.0.x and v3.1.x changes |
| v3.1.2 | 2026-04-12 | Remove min-width, keep mobile responsive |
| v3.1.1 | 2026-04-12 | Update viewport width from 1400 to 1440-1800px |
| v3.1.0 | 2026-04-12 | Add config.ini support to hide drives (D,E,F hidden by default) |
| v3.0.9 | 2026-04-12 | Fix network drives detection using psutil remote flag |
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