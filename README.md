# PC Statistics Web App (ctop)

A Flask-based web application that serves real-time PC statistics via REST API and HTML dashboard with live gauges.

## Overview

This application monitors and exposes system information including:
- **PC Specs** - CPU, memory, OS details, uptime
- **GPU Specs** - NVIDIA GPU monitoring via NVML with utilization gauges
- **Temperatures** - CPU/GPU temps from LibreHardwareMonitor and NVML
- **Drive Specs** - Disk usage, partitions, I/O stats (local drives only)
- **Network Drives** - Mapped network drives on Windows

## Architecture

```
┌───────────────────────────────────────────┐
│           Flask Web Server                │
├───────────────────────────────────────────┤
│  ┌─────────────────────────────────────┐  │
│  │       Data Collection Layer         │  │
│  ├─────────────────────────────────────┤  │
│  │  psutil      nvidia-ml-py   winreg  │  │
│  │  (general)    (NVIDIA)     (Windows)│  │
│  └─────────────────────────────────────┘  │
├───────────────────────────────────────────┤
│            API Endpoints                  │
│  - /api/pc                                │
│  - /api/gpu                               │
│  - /api/temperatures                      │
│  - /api/drives                            │
│  - /api/network-drives                    │
│  - /api/all (batch)                       │
└───────────────────────────────────────────┘
```

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Run LibreHardwareMonitor with Remote Web Server enabled (port 8085)

# Run the application
python app.py
```

## Dependencies

```
flask>=2.0.0
psutil>=5.9.0
nvidia-ml-py>=11.0.0
requests>=2.28.0
pytest>=7.0.0
```

## Usage

Once running, visit:
- **Dashboard**: http://localhost:18082
- **PC Stats API**: http://localhost:18082/api/pc
- **GPU Specs API**: http://localhost:18082/api/gpu
- **Temperatures API**: http://localhost:18082/api/temperatures
- **Drives API**: http://localhost:18082/api/drives
- **Network Drives API**: http://localhost:18082/api/network-drives
- **Batch API**: http://localhost:18082/api/all
- **Health Check**: http://localhost:18082/health

## Configuration

Edit `config.ini` to customize behavior:

```ini
[drives]
# Drive letters to hide from the dashboard (comma-separated)
hide_drives=D,E,F

[network]
# HTTP timeout for LHM API calls in seconds
http_timeout=5.0

[cache]
# Temperature data cache TTL in seconds
temperature_ttl=10

[monitoring]
# LibreHardwareMonitor port
lhm_port=8085

[server]
# Enable debug mode (true/false)
debug_mode=false

# Port to listen on
port=18082

# Rate limiting: requests per minute per IP (0 = disabled)
rate_limit=0
```

Restart the Flask app after modifying the configuration.

## Temperature Sources

| Source | Port | CPU Temps | GPU Temps |
|--------|------|-----------|-----------|
| LibreHardwareMonitor | 8085 | ✅ Yes | ✅ Excellent |
| NVML (NVIDIA) | N/A | ❌ No | ✅ Best |

### Temperature API Response

The `/api/temperatures` endpoint includes a `source_details` field for diagnostics:

```json
{
  "source": "LibreHardwareMonitor",
  "source_details": "LibreHardwareMonitor (temps: 12) | NVML (GPU temp available)",
  "hardware_monitor_temps": [
    {"name": "Core 0", "value": 45.5},
    {"name": "Core 1", "value": 46.2}
  ],
  "nvidia_nvml": {"gpu_temperature_celsius": 52},
  "note": "Enable Remote Web Server in LibreHardwareMonitor (port 8085)"
}
```

## Kindle Dashboard

The app includes a Kindle-optimized dashboard (`/kindle`) with:
- Black & white e-ink friendly styling
- Monospace font for readability
- Compact layout for low resolution
- Auto-detection: Kindle browsers are automatically served the Kindle dashboard on `/`

## Features

### Security
- **Rate Limiting**: Configurable per-IP request limiting via `rate_limit` in `[server]` section
- **Debug Mode**: Disabled by default; enable via `debug_mode=true` in `[server]` section

### Performance
- **Temperature Caching**: TTL-based cache (default 10s) to reduce LHM polling
- **Batch Endpoint**: `/api/all` returns all stats in one request
- **Staggered Refresh**: Dashboard initializes cards with delayed loads to reduce peak HTTP requests

### Reliability
- **Thread-Safe Cache**: Temperature cache, rate limiter, and NVML counter each use dedicated threading locks to prevent race conditions
- **Graceful Degradation**: All collectors handle errors and return fallback data

## Testing

### Rate Limiting
```bash
# Set rate_limit=5 in config.ini [server] section, then:
curl http://localhost:18082/api/pc   # works
curl http://localhost:18082/api/pc   # works (5 rapid requests)
# 6th request returns HTTP 429
```

### Debug Mode
- Set `debug_mode=true` in `config.ini` `[server]` section
- Restart server
- Flask debugger appears on errors

### Temperature Diagnostics
- Stop LibreHardwareMonitor
- Call `/api/temperatures`
- Verify `source_details` shows appropriate error message

### Performance
- Open browser dev tools Network tab
- Refresh dashboard page
- Verify staggered loading (requests don't all fire at once)
- Check that total requests are reduced when using batch endpoint

## Backward Compatibility

All changes are backward compatible:
- New config options have sensible defaults
- Existing endpoints unchanged (rate limiting is opt-in)
- Batch endpoint is additive (doesn't replace existing endpoints)
- JavaScript improvements degrade gracefully if localStorage unavailable

## Future Enhancements

Potential additions for next iteration:
1. WebSocket support for real-time updates
2. Caching layer (Redis/Memcached) for temperature data
3. API versioning for future breaking changes
4. Authentication/authorization for sensitive endpoints
5. Export functionality (CSV/PDF reports)

## Changelog

### v3.2.1 (2026-04-29)
- Added `_nvml_count_lock` to protect the NVML reference counter from concurrent init/shutdown races (two threads could previously both call `nvmlInit()` when count was 0)
- Fixed undefined `DIST_DIR` variable in `build_ctop.py` that prevented building the executable

### v3.2.0 (2026-04-27)
- Added thread-safe temperature cache with threading locks
- Added NVML singleton init with reference counting
- Fixed `api_all()` batch endpoint (was returning all None due to Response objects)
- Fixed disk I/O stats key mismatch for `\\.\PHYSICALDRIVE0` devices
- Moved server port to `config.ini` `[server] port`
- Removed duplicate `main()` code
- Added configurable port via config

### v3.1.3 (2026-04-12)
- Update markdown docs for v3.0.x and v3.1.x changes

### v3.1.2 (2026-04-12)
- Remove min-width, keep mobile responsive

### v3.1.1 (2026-04-12)
- Update viewport width from 1400 to 1440-1800px

### v3.1.0 (2026-04-12)
- Add config.ini support to hide drives (D,E,F hidden by default)

### v3.0.9 (2026-04-12)
- Fix network drives detection using psutil remote flag

### v3.0.8 (2026-04-12)
- Swapped GPU Specs and Temperatures card positions

### v3.0.7 (2026-04-12)
- Removed duplicate GPU temperature from GPU Specs card

### v3.0.6 (2026-04-12)
- Fixed temperature card display, consolidated GPU temps

### v3.0.5 (2026-04-12)
- Split drives into Local and Network cards

### v3.0.4 (2026-04-12)
- Added temperature dashboard card with CPU/GPU temps

### v3.0.3 (2026-04-12)
- Fixed LHM temperature sensor detection (□C encoding)

### v3.0.2 (2026-04-12)
- Added LibreHardwareMonitor support as fallback

### v3.0.1 (2026-04-12)
- Cleaned up test files, finalized temperature endpoint

## License

MIT
