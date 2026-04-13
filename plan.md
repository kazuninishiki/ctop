# Implementation Plan

## Phase 1: Project Setup (Completed)
- [x] Create `project.md` - Project overview and documentation
- [x] Create `requirements.txt` with dependencies
- [x] Create `app.py` - Main Flask application
- [x] Create `templates/` directory for HTML templates

## Phase 2: Data Collection Functions (Completed)

### PC Stats (psutil + winreg)
- [x] CPU info (cores, frequency, usage)
- [x] Memory info (total, used, available)
- [x] OS version and hostname
- [x] Uptime calculation
- [x] Boot time

### GPU Stats (pynvml)
- [x] Initialize NVML
- [x] GPU count detection
- [x] GPU name, brand
- [x] Memory usage (total, free, used)
- [x] Temperature sensors
- [x] Utilization rates
- [x] Power usage
- [x] Shutdown NVML

### Drive Stats (psutil)
- [x] Disk partitions
- [x] Disk usage per partition
- [x] Disk I/O stats
- [x] Read/write speeds

### Network Drives (winreg + psutil remote flag)
- [x] Query registry for mapped drives
- [x] Drive letter mapping
- [x] UNC path resolution
- [x] Connection status via psutil `remote` mount option

## Phase 3: Flask Application (Completed)

### Routes
- [x] `/` - HTML dashboard page
- [x] `/api/pc` - JSON PC stats endpoint
- [x] `/api/gpu` - JSON GPU stats endpoint
- [x] `/api/temperatures` - JSON temperatures endpoint
- [x] `/api/drives` - JSON drives endpoint
- [x] `/api/network-drives` - JSON network drives endpoint

### Template
- [x] Create `templates/dashboard.html`
- [x] ayu theme color scheme (dark, with #FFB450 orange accent)
- [x] Responsive grid layout
- [x] Cards for each stats section
- [x] Auto-refresh functionality via JavaScript
- [x] JavaScript timer cleanup on page navigation

## Phase 4: Testing & Documentation (Completed)

- [x] Test all endpoints on Windows 11
- [x] Verify NVIDIA GPU detection
- [x] Check network drive mapping
- [x] Update `README.md` with usage instructions

## Phase 5: Enhancements (Completed)

### Temperature Support
- [x] LibreHardwareMonitor support (port 8085)
- [x] OpenHardwareMonitor fallback (port 8086)
- [x] Fix temperature sensor encoding detection (□C)
- [x] Consolidate GPU temperatures to single card
- [x] Hide duplicate GPU temp from GPU Specs card

### UI/UX Improvements
- [x] Split drives into Local and Network cards
- [x] Add temperature dashboard card
- [x] Swap GPU Stats and Temperature card positions
- [x] Updated viewport width (1400px → 1800px max-width)

### Reliability & Stability
- [x] Implement logging with file rotation
- [x] Implement temperature data caching (TTL)
- [x] Add unit tests for core functions
- [x] Make HTTP timeouts and cache TTL configurable via config.ini