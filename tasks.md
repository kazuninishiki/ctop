# Tasks Breakdown

## Task 1: Create requirements.txt
**Priority**: High  
**Estimate**: 5 minutes

Create `requirements.txt` with:
```
flask>=2.0.0
psutil>=5.9.0
pynvml>=11.0.0
```

---

## Task 2: Create app.py structure
**Priority**: High  
**Estimate**: 30 minutes

Create the main Flask application with:
- Import statements (flask, psutil, pynvml, winreg, os, json)
- Initialize NVML
- Route definitions for all endpoints
- Error handling and graceful shutdown

---

## Task 3: Implement PC stats collection
**Priority**: High  
**Estimate**: 20 minutes

Create function `get_pc_stats()` using:
- `psutil.cpu_count()` - logical and physical cores
- `psutil.virtual_memory()` - RAM info
- `platform.system()` + `platform.release()` - OS version
- `socket.gethostname()` - hostname
- `psutil.boot_time()` + `datetime` - uptime calculation

---

## Task 4: Implement GPU stats collection
**Priority**: High  
**Estimate**: 25 minutes

Create function `get_gpu_stats()` using pynvml:
- Initialize NVML with `pynvml.nvmlInit()`
- Get device count with `nvmlDeviceGetCount()`
- For each device, collect:
  - Name via `nvmlDeviceGetName()`
  - Memory (total/free/used)
  - Temperature via `nvmlDeviceGetTemperature()`
  - Utilization via `nvmlDeviceGetUtilizationRates()`
- Shutdown NVML with `nvmlShutdown()`

---

## Task 5: Implement Drive stats collection
**Priority**: High  
**Estimate**: 15 minutes

Create function `get_drive_stats()` using psutil:
- `psutil.disk_partitions()` - list all partitions
- `psutil.disk_usage()` - usage per partition
- `psutil.disk_io_counters()` - I/O statistics

---

## Task 6: Implement Network Drives collection
**Priority**: Medium  
**Estimate**: 20 minutes

Create function `get_network_drives()` using winreg:
- Query registry key `HKEY_CURRENT_USER\Network`
- Enumerate subkeys (drive letters)
- Read `RemotePath` value for UNC paths
- Check connection status

---

## Task 7: Implement Flask routes
**Priority**: High  
**Estimate**: 20 minutes

Create API endpoints:
- `@app.route('/api/pc')` - return PC stats JSON
- `@app.route('/api/gpu')` - return GPU stats JSON
- `@app.route('/api/drives')` - return drive stats JSON
- `@app.route('/api/network-drives')` - return network drives JSON

---

## Task 8: Create HTML dashboard template
**Priority**: Medium  
**Estimate**: 25 minutes

Create `templates/dashboard.html` with:
- Modern CSS (Bootstrap or custom)
- Responsive grid layout
- Cards for each stats section
- Auto-refresh functionality via JavaScript

---

## Task 9: Testing and validation
**Priority**: High  
**Estimate**: 30 minutes

Test all endpoints:
1. Start app: `python app.py`
2. Visit `http://localhost:5000`
3. Verify JSON responses work
4. Check NVIDIA GPU data is accurate
5. Verify network drives are detected

---

## Task 10: Documentation
**Priority**: Low  
**Estimate**: 10 minutes

Update files:
- Update `README.md` with installation and usage instructions
- Add example output for each endpoint