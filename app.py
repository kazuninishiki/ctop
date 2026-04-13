"""
PC Statistics Web App - Main Flask Application

Serves real-time PC statistics including:
- PC specs (CPU, memory, OS)
- GPU specs (NVIDIA via NVML/pynvml)
- Drive specs (disk usage, partitions)
- Network drives (mapped drives on Windows)
- CPU temperature (via OpenHardwareMonitor)

Dependencies: flask, psutil, pynvml, requests
"""

import configparser
import json
import logging
import platform
import socket
import datetime
import winreg
from functools import wraps

import psutil
import requests
from flask import Flask, jsonify, render_template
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

# OpenHardwareMonitor/LibreHardwareMonitor URLs
OHM_URL = "http://localhost:8085/data.json"
LHM_URL = "http://localhost:8086/data.json"

# Temp cache for temperature data (stores raw sensor list)
temperature_cache = None
temperature_cache_time = 0

app = Flask(__name__)


def walk_tree(node, results=None):
    """Recursively walk OHM JSON tree to find sensor nodes"""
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
    """Get cached temperature data or fetch fresh data if expired"""
    global temperature_cache, temperature_cache_time

    current_time = datetime.datetime.now().timestamp()

    # Check if cache is still valid
    if temperature_cache is not None and (current_time - temperature_cache_time) < TEMPERATURE_CACHE_TTL:
        logger.debug("Using cached temperature data")
        return temperature_cache, "cached"

    # Cache expired or fresh start - fetch new data
    try:
        r = requests.get(OHM_URL, timeout=HTTP_TIMEOUT)
        if r.status_code == 200:
            data = r.json()
            all_nodes = walk_tree(data)

            temps = []
            for node in all_nodes:
                value_str = str(node.get('Value', ''))
                # Match both °C and □C (encoding issue with some sensors)
                if '°C' in value_str or '□C' in value_str:
                    temps.append({
                        'name': node['Text'],
                        'value': node['Value']
                    })

            temperature_cache = temps
            temperature_cache_time = current_time

            logger.debug(f"Cached {len(temps)} temperature sensors")
            return temps, "OpenHardwareMonitor/LibreHardwareMonitor"
    except Exception as e:
        logger.warning(f"Failed to fetch OHM temperatures: {e}")

    # Fallback to LHM if OHM fails
    try:
        r = requests.get(LHM_URL, timeout=HTTP_TIMEOUT)
        if r.status_code == 200:
            data = r.json()
            all_nodes = walk_tree(data)

            temps = []
            for node in all_nodes:
                value_str = str(node.get('Value', ''))
                if '°C' in value_str or '□C' in value_str:
                    temps.append({
                        'name': node['Text'],
                        'value': node['Value']
                    })

            temperature_cache = temps
            temperature_cache_time = current_time

            logger.debug(f"Fetched from LHM, cached {len(temps)} temperature sensors")
            return temps, "LibreHardwareMonitor"
    except Exception as e:
        logger.warning(f"Failed to fetch LHM temperatures: {e}")

    return None, None


def get_ohm_temperatures():
    """Get temperatures from OpenHardwareMonitor or LibreHardwareMonitor"""
    return get_cached_temperatures()


@app.route('/')
def index():
    """Render the HTML dashboard"""
    return render_template('dashboard.html')


@app.route('/api/pc')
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
def api_temperatures():
    """
    CPU and GPU temperatures endpoint

    Returns:
        dict: All available temperatures from OHM, LHM, and NVML
    """
    # Get temperatures from OpenHardwareMonitor or LibreHardwareMonitor (with caching)
    temps, source = get_ohm_temperatures()

    # Get GPU temperature from NVML
    gpu_temp = None
    if NVML_AVAILABLE:
        try:
            pynvml.nvmlInit()
            device_count = pynvml.nvmlDeviceGetCount()
            if device_count > 0:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                gpu_temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            pynvml.nvmlShutdown()
        except Exception as e:
            logger.warning(f"Failed to fetch GPU temperature: {e}")

    result = {
        "source": source or "None",
        "hardware_monitor_temps": temps if temps else [],
        "nvidia_nvml": {"gpu_temperature_celsius": gpu_temp} if gpu_temp is not None else None,
        "note": "Enable Remote Web Server in OpenHardwareMonitor (port 8085) or LibreHardwareMonitor (port 8086)"
    }

    return result


@app.route('/api/drives')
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
def api_network_drives():
    """
    Connected network drives endpoint

    Returns:
        dict: List of mapped network drives with UNC paths
    """
    try:
        network_drives = []

        # Query HKEY_CURRENT_USER\Network for mapped drives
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

            # Also check HKEY_CURRENT_USER\Network for drive letters directly
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\MapNumber") as key:
                    index = 0
                    while True:
                        try:
                            value_name = winreg.EnumValue(key, index)
                            if value_name[0].startswith("Drive"):
                                drive_letter = value_name[0][-1] + ":"
                                remote_path = str(value_name[1])
                                network_drives.append({
                                    "drive_letter": drive_letter,
                                    "unc_path": remote_path,
                                    "status": "connected"
                                })
                        except OSError:
                            break
            except FileNotFoundError:
                pass

        except FileNotFoundError:
            # No mapped drives found in registry
            pass

        return {
            "drives": network_drives,
            "count": len(network_drives)
        }
    except Exception as e:
        return {"error": str(e), "message": "Failed to collect network drive info"}


if __name__ == '__main__':
    print("Starting PC Statistics Web Server...")
    print("Visit http://localhost:18082 for the dashboard")
    app.run(debug=True, host='0.0.0.0', port=18082)


def main():
    """Entry point for uv run app.py"""
    print("Starting PC Statistics Web Server...")
    print("Visit http://localhost:18082 for the dashboard")
    app.run(debug=True, host='0.0.0.0', port=18082)
