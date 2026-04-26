"""
PC Statistics Web App - Main Flask Application

Serves real-time PC statistics including:
- PC specs (CPU, memory, OS)
- GPU specs (NVIDIA via NVML/pynvml)
- Drive specs (disk usage, partitions)
- Network drives (mapped drives on Windows)
- CPU/GPU temperatures (via LibreHardwareMonitor)

Dependencies: flask, psutil, pynvml, requests
"""

import configparser
import json
import logging
import platform
import socket
import datetime
import winreg
from functools import wraps, lru_cache
from collections import defaultdict
from time import time

import psutil
import requests
from flask import Flask, jsonify, render_template, request
import warnings

# Suppress the deprecation warning from nvidia-ml-py
warnings.filterwarnings('ignore', message='.*The pynvml package is deprecated.*')

try:
    import pynvml
    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Load configuration first (before other config-dependent code)
config = configparser.ConfigParser()
config.read('config.ini')

HIDDEN_DRIVES = config.get('drives', 'hide_drives', fallback='').split(',')
HIDDEN_DRIVES = [d.strip().upper() for d in HIDDEN_DRIVES if d.strip()]

# HTTP timeout configuration (configurable via config.ini)
HTTP_TIMEOUT = config.getfloat('network', 'http_timeout', fallback=5.0)

# Temperature cache TTL from config
TEMPERATURE_CACHE_TTL = config.getint('cache', 'temperature_ttl', fallback=10)

# Server configuration from config.ini
DEBUG_MODE = config.getboolean('server', 'debug_mode', fallback=False)
RATE_LIMIT = config.getint('server', 'rate_limit', fallback=0)

# LibreHardwareMonitor URL (configurable via config.ini)
LHM_PORT = config.getint('monitoring', 'lhm_port', fallback=8085)
LHM_URL = f"http://localhost:{LHM_PORT}/data.json"


# Temp cache for temperature data (stores raw sensor list with unit stripped)
temperature_cache = None
temperature_cache_time = 0

# Rate limiting storage: {ip: [timestamps]}
rate_limit_store = defaultdict(list)


def rate_limit_decorator(f):
    """Decorator to limit API requests per IP address"""
    if RATE_LIMIT <= 0:
        return f
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        client_ip = request.remote_addr
        current_time = time()
        
        # Clean old timestamps (older than 60 seconds)
        rate_limit_store[client_ip] = [
            ts for ts in rate_limit_store[client_ip] 
            if current_time - ts < 60
        ]
        
        # Check if limit exceeded
        if len(rate_limit_store[client_ip]) >= RATE_LIMIT:
            return jsonify({
                "error": "Rate limit exceeded",
                "message": f"Too many requests. Please wait {60 - (current_time - rate_limit_store[client_ip][-1]) if rate_limit_store[client_ip] else 60:.0f}s"
            }), 429
        
        # Record this request
        rate_limit_store[client_ip].append(current_time)
        return f(*args, **kwargs)
    
    return decorated_function


app = Flask(__name__)


def walk_tree(node, results=None):
    """Recursively walk LHM JSON tree to find sensor nodes"""
    if results is None:
        results = []
    if isinstance(node, dict):
        if 'Text' in node and 'Value' in node:
            results.append(node)
        for k, v in node.items():
            walk_tree(v, results)
    elif isinstance(node, list):
        for item in node:
            walk_tree(item, results)
    return results


def get_cached_temperatures():
    """Get cached temperature data or fetch fresh data if expired.
    Returns all sensor temps with original LHM names, value as float."""
    global temperature_cache, temperature_cache_time

    current_time = datetime.datetime.now().timestamp()

    # Check if cache is still valid
    if temperature_cache is not None and (current_time - temperature_cache_time) < TEMPERATURE_CACHE_TTL:
        logger.debug("Using cached temperature data")
        return temperature_cache, "cached"

    # Cache expired or fresh start - fetch from LHM only
    try:
        r = requests.get(LHM_URL, timeout=HTTP_TIMEOUT)
        if r.status_code == 200:
            data = r.json()
            all_nodes = walk_tree(data)

            temps = []
            for node in all_nodes:
                value_str = str(node.get('Value', ''))
                # Match both °C and □C (encoding issue with some sensors)
                if '°C' not in value_str and '□C' not in value_str:
                    continue
                # Strip unit suffix, convert to float for template formatting
                clean_val = value_str.replace('°C', '').replace('□C', '')
                try:
                    float_val = float(clean_val)
                except ValueError:
                    continue
                temps.append({
                    'name': node['Text'],  # Keep original LHM name intact
                    'value': float_val
                })

            temperature_cache = temps
            temperature_cache_time = current_time

            logger.debug(f"Fetched from LHM, cached {len(temps)} temperature sensors")
            return temps, "LibreHardwareMonitor"
    except Exception as e:
        logger.warning(f"Failed to fetch LHM temperatures: {e}")

    return None, None


def is_kindle_browser():
    """Detect Kindle browser by User-Agent string"""
    ua = request.headers.get('User-Agent', '').lower()
    return 'kindle' in ua or 'silk' in ua


@app.route('/')
@rate_limit_decorator
def index():
    """Render the HTML dashboard. Auto-redirect to /kindle if Kindle detected."""
    if is_kindle_browser():
        return render_template('kindle_dashboard.html', **_build_kindle_data())
    return render_template('dashboard.html')


@app.route('/kindle')
@rate_limit_decorator
def kindle():
    """Kindle-optimized dashboard (B&W e-ink, monospace, compact)"""
    if not is_kindle_browser():
        # Still serve it to non-Kindle browsers — user may want preview
        pass
    return render_template('kindle_dashboard.html', **_build_kindle_data())


def _build_kindle_data():
    """Build all data dicts needed by kindle template"""
    import time as _time
    timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    base = 'http://localhost:18082'

    # PC data
    try:
        pc_resp = requests.get(base + '/api/pc', timeout=HTTP_TIMEOUT)
        pc_data = pc_resp.json() if pc_resp.status_code == 200 else {}
        pc_ok = True
    except Exception:
        pc_data, pc_ok = {}, False

    # GPU data
    try:
        gpu_resp = requests.get(base + '/api/gpu', timeout=HTTP_TIMEOUT)
        gpu_raw = gpu_resp.json() if gpu_resp.status_code == 200 else {}
        gpu_ok = True
    except Exception:
        gpu_raw, gpu_ok = {}, False

    # Temperature data
    try:
        temp_resp = requests.get(base + '/api/temperatures', timeout=HTTP_TIMEOUT)
        temp_raw = temp_resp.json() if temp_resp.status_code == 200 else {}
        temp_ok = True
    except Exception:
        temp_raw, temp_ok = {}, False

    # Drive data
    try:
        dr_resp = requests.get(base + '/api/drives', timeout=HTTP_TIMEOUT)
        dr_data = dr_resp.json() if dr_resp.status_code == 200 else {}
        dr_ok = True
    except Exception:
        dr_data, dr_ok = {}, False

    # Network drive data
    try:
        net_resp = requests.get(base + '/api/network-drives', timeout=HTTP_TIMEOUT)
        net_data = net_resp.json() if net_resp.status_code == 200 else {}
        net_ok = True
    except Exception:
        net_data, net_ok = {}, False

    return {
        'pc_data': pc_data, 'gpu_raw': gpu_raw, 'temp_raw': temp_raw,
        'dr_data': dr_data, 'net_data': net_data,
        'pc_ok': pc_ok, 'gpu_ok': gpu_ok, 'temp_ok': temp_ok,
        'dr_ok': dr_ok, 'net_ok': net_ok,
        'timestamp': timestamp,
        'refresh_url': '/kindle?r=' + str(int(_time.time())),
    }


@app.route('/api/pc')
@rate_limit_decorator
def api_pc():
    """
    PC specs and details endpoint

    Returns:
        dict: CPU, memory, OS, uptime information
    """
    try:
        cpu_count = psutil.cpu_count(logical=True)
        cpu_physical = psutil.cpu_count(logical=False)

        boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.datetime.now() - boot_time

        mem = psutil.virtual_memory()
        disk_usage = psutil.disk_usage('/')

        # Get CPU usage percentage
        cpu_percent = psutil.cpu_percent(interval=0.1)

        return {
            "cpu": {
                "physical_cores": cpu_physical,
                "logical_cores": cpu_count,
                "frequency_mhz": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None,
                "percent": cpu_percent
            },
            "memory": {
                "total_gb": round(mem.total / (1024**3), 2),
                "available_gb": round(mem.available / (1024**3), 2),
                "used_gb": round(mem.used / (1024**3), 2),
                "percent": mem.percent
            },
            "disk": {
                "total_gb": round(disk_usage.total / (1024**3), 2),
                "used_gb": round(disk_usage.used / (1024**3), 2),
                "free_gb": round(disk_usage.free / (1024**3), 2),
                "percent": disk_usage.percent
            },
            "os": {
                "system": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "hostname": socket.gethostname()
            },
            "uptime_seconds": int(uptime.total_seconds()),
            "boot_time": boot_time.isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to collect PC stats: {e}")
        return {"error": str(e), "message": "Failed to collect PC stats. Check logs for details."}


@app.route('/api/gpu')
@rate_limit_decorator
def api_gpu():
    """
    NVIDIA GPU specs and details endpoint

    Returns:
        dict: GPU count, list of GPUs with specifications
    """
    if not NVML_AVAILABLE:
        return {
            "error": "NVIDIA GPU library not installed",
            "message": "Install nvidia-ml-py to get NVIDIA GPU stats"
        }

    try:
        # Initialize NVML using pynvml module
        pynvml.nvmlInit()

        device_count = pynvml.nvmlDeviceGetCount()
        gpus = []

        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)

            # Handle both old (bytes) and new (str) pynvml versions
            gpu_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode('utf-8')

            gpu_info = {
                "index": i,
                "name": gpu_name,
                "memory": {},
                "temperature": {},
                "utilization": {},
                "power": {}
            }

            # Memory info
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu_info["memory"] = {
                "total_mb": mem_info.total // (1024**2),
                "free_mb": mem_info.free // (1024**2),
                "used_mb": mem_info.used // (1024**2)
            }

            # Temperature
            gpu_info["temperature"]["gpu"] = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)

            # Utilization rates
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_info["utilization"] = {
                "gpu": util.gpu,
                "memory": util.memory
            }

            # Power
            try:
                power = pynvml.nvmlDeviceGetPowerUsage(handle)
                gpu_info["power"]["watts"] = round(power / 1000, 2)
            except Exception:
                pass

            gpus.append(gpu_info)

        pynvml.nvmlShutdown()

        return {
            "count": device_count,
            "gpus": gpus
        }
    except Exception as e:
        if NVML_AVAILABLE:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
        logger.error(f"Failed to collect GPU stats: {e}")
        return {"error": str(e), "message": "Failed to collect GPU stats. Check logs for details."}


@app.route('/api/temperatures')
@rate_limit_decorator
def api_temperatures():
    """
    CPU and GPU temperatures endpoint

    Returns:
        dict: All available temperatures from LHM and NVML
    """
    # Get temperatures from LibreHardwareMonitor (with caching)
    temps, source = get_cached_temperatures()

    # Get GPU temperature from NVML
    gpu_temp = None
    nvml_error = None
    if NVML_AVAILABLE:
        try:
            pynvml.nvmlInit()
            device_count = pynvml.nvmlDeviceGetCount()
            if device_count > 0:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                gpu_temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            pynvml.nvmlShutdown()
        except Exception as e:
            nvml_error = str(e)
            logger.warning(f"Failed to fetch GPU temperature from NVML: {e}")

    # Build detailed source information
    source_info = []
    if source and source != "None":
        source_info.append(f"{source} (temps: {len(temps) if temps else 0})")
    if nvml_error:
        source_info.append(f"NVML (error: {nvml_error})")
    elif gpu_temp is not None:
        source_info.append("NVML (GPU temp available)")

    result = {
        "source": source or "None",
        "source_details": " | ".join(source_info) if source_info else "No temperature sources available",
        "hardware_monitor_temps": temps if temps else [],
        "nvidia_nvml": {"gpu_temperature_celsius": gpu_temp} if gpu_temp is not None else None,
        "note": "Enable Remote Web Server in LibreHardwareMonitor (port 8085)"
    }

    return result


@app.route('/api/drives')
@rate_limit_decorator
def api_drives():
    """
    Disk drive specs and details endpoint

    Returns:
        dict: List of partitions with usage info, I/O statistics
    """
    try:
        partitions = psutil.disk_partitions(all=True)

        drives = []
        for partition in partitions:
            # Skip hidden drives configured in config.ini
            device_letter = partition.device.replace('\\', '').replace(':', '').upper()
            if device_letter in HIDDEN_DRIVES:
                continue

            try:
                usage = psutil.disk_usage(partition.mountpoint)
                drive_info = {
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "fstype": partition.fstype,
                    "opts": partition.opts,
                    "total_gb": round(usage.total / (1024**3), 2),
                    "used_gb": round(usage.used / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "percent": usage.percent
                }

                # Try to get I/O stats for this device
                try:
                    io_stats = psutil.disk_io_counters(perdisk=True).get(partition.device.replace('\\', '').replace(':', ''), {})
                    drive_info["read_bytes"] = getattr(io_stats, 'read_bytes', 0)
                    drive_info["write_bytes"] = getattr(io_stats, 'write_bytes', 0)
                except Exception:
                    pass

                drives.append(drive_info)
            except Exception as e:
                # Skip partitions we can't access
                continue

        io_counters = psutil.disk_io_counters()

        return {
            "partitions": drives,
            "total_read_bytes": getattr(io_counters, 'read_bytes', 0),
            "total_write_bytes": getattr(io_counters, 'write_bytes', 0)
        }
    except Exception as e:
        return {"error": str(e), "message": "Failed to collect drive stats"}


@app.route('/api/network-drives')
@rate_limit_decorator
def api_network_drives():
    """
    Connected network drives endpoint

    Returns:
        dict: List of mapped network drives with UNC paths
    """
    try:
        network_drives = []

        # Use psutil to detect remote drives (more reliable than registry)
        partitions = psutil.disk_partitions(all=True)
        for partition in partitions:
            if 'remote' in partition.opts.lower():
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    network_drives.append({
                        "drive_letter": partition.device.upper(),
                        "mountpoint": partition.mountpoint,
                        "unc_path": partition.device,  # Use device as UNC path reference
                        "status": "connected",
                        "total_gb": round(usage.total / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "free_gb": round(usage.free / (1024**3), 2),
                        "percent": usage.percent
                    })
                except Exception:
                    # Skip partitions we can't access
                    network_drives.append({
                        "drive_letter": partition.device.upper(),
                        "mountpoint": partition.mountpoint,
                        "unc_path": partition.device,
                        "status": "connected",
                        "error": "Unable to get usage stats"
                    })

        # Fallback: Try registry query if psutil found nothing
        if not network_drives:
            try:
                key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\MapNumber"
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    index = 0
                    while True:
                        try:
                            drive_letter, remote_path, _ = winreg.EnumValue(key, index)
                            # Convert drive letter (e.g., "Z:") to drive letter only
                            drive_num = int(drive_letter[-1]) + 1
                            network_drives.append({
                                "drive_letter": f"{chr(65 + drive_num - 1)}:",
                                "unc_path": remote_path,
                                "status": "connected"
                            })
                            index += 1
                        except OSError:
                            break
            except (FileNotFoundError, OSError):
                # No mapped drives found in registry either
                pass

        return {
            "drives": network_drives,
            "count": len(network_drives)
        }
    except Exception as e:
        logger.error(f"Failed to collect network drive info: {e}")
        return {"error": str(e), "message": "Failed to collect network drive info"}


@app.route('/api/all')
@rate_limit_decorator
def api_all():
    """
    Batch endpoint - returns all PC statistics in a single request

    Returns:
        dict: Combined PC, GPU, temperatures, drives, and network drives data
    """
    try:
        # Collect all data in parallel using concurrent.futures would be ideal,
        # but for simplicity we'll collect sequentially (NVML can only be accessed once)
        pc_data = api_pc()
        gpu_data = api_gpu()
        temp_data = api_temperatures()
        drives_data = api_drives()
        network_data = api_network_drives()

        return {
            "timestamp": datetime.datetime.now().isoformat(),
            "pc": pc_data if not isinstance(pc_data, dict) or "error" not in pc_data else None,
            "gpu": gpu_data if not isinstance(gpu_data, dict) or "error" not in gpu_data else None,
            "temperatures": temp_data if not isinstance(temp_data, dict) or "error" not in temp_data else None,
            "drives": drives_data if not isinstance(drives_data, dict) or "error" not in drives_data else None,
            "network_drives": network_data if not isinstance(network_data, dict) or "error" not in network_data else None
        }
    except Exception as e:
        logger.error(f"Failed to collect all stats: {e}")
        return {"error": str(e), "message": "Failed to collect all statistics"}


if __name__ == '__main__':
    print("Starting PC Statistics Web Server...")
    print("Visit http://localhost:18082 for the dashboard")
    app.run(debug=DEBUG_MODE, host='0.0.0.0', port=18082)


def main():
    """Entry point for uv run app.py"""
    print("Starting PC Statistics Web Server...")
    print("Visit http://localhost:18082 for the dashboard")
    app.run(debug=DEBUG_MODE, host='0.0.0.0', port=18082)
