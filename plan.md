# Implementation Plan

## Phase 1: Project Setup (Current)
- [x] Create `project.md` - Project overview and documentation
- [ ] Create `requirements.txt` with dependencies
- [ ] Create `app.py` - Main Flask application
- [ ] Create `templates/` directory for HTML templates

## Phase 2: Data Collection Functions

### PC Stats (psutil + winreg)
- [ ] CPU info (cores, frequency, usage)
- [ ] Memory info (total, used, available)
- [ ] OS version and hostname
- [ ] Uptime calculation
- [ ] Boot time

### GPU Stats (pynvml)
- [ ] Initialize NVML
- [ ] GPU count detection
- [ ] GPU name, brand
- [ ] Memory usage (total, free, used)
- [ ] Temperature sensors
- [ ] Utilization rates
- [ ] Power usage
- [ ] Shutdown NVML

### Drive Stats (psutil)
- [ ] Disk partitions
- [ ] Disk usage per partition
- [ ] Disk I/O stats
- [ ] Read/write speeds

### Network Drives (winreg)
- [ ] Query registry for mapped drives
- [ ] Drive letter mapping
- [ ] UNC path resolution
- [ ] Connection status

## Phase 3: Flask Application

### Routes
- [ ] `/` - HTML dashboard page
- [ ] `/api/pc` - JSON PC stats endpoint
- [ ] `/api/gpu` - JSON GPU stats endpoint
- [ ] `/api/drives` - JSON drives endpoint
- [ ] `/api/network-drives` - JSON network drives endpoint

### Template
- [ ] Create `templates/dashboard.html`
- [ ] CSS styling for modern dashboard look
- [ ] JavaScript for dynamic data loading

## Phase 4: Testing & Documentation

- [ ] Test all endpoints on Windows 11
- [ ] Verify NVIDIA GPU detection
- [ ] Check network drive mapping
- [ ] Update `README.md` with usage instructions