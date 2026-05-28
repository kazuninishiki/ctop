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
import datetime
import logging
import os
import platform
import socket
import threading
import warnings
import winreg
from collections import defaultdict
from functools import lru_cache, wraps
from time import time

import psutil
import requests
from flask import Flask, jsonify, render_template, request

# Suppress the deprecation warning from nvidia-ml-py
warnings.filterwarnings("ignore", message=".*The pynvml package is deprecated.*")

try:
    import pynvml

    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False

# NVML singleton init tracking
_nvml_init_count = 0


def _nvml_init():
    """Thread-safe NVML initialization with reference counting."""
    global _nvml_init_count
    with _nvml_count_lock:
        if _nvml_init_count == 0:
            pynvml.nvmlInit()
        _nvml_init_count += 1


def _nvml_shutdown():
    """Thread-safe NVML shutdown with reference counting."""
    global _nvml_init_count
    with _nvml_count_lock:
        if _nvml_init_count <= 0:
            return
        _nvml_init_count -= 1
        if _nvml_init_count <= 0:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
            _nvml_init_count = 0


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Load configuration first (before other config-dependent code)
config = configparser.ConfigParser()
config.read("config.ini")

HIDDEN_DRIVES = config.get("drives", "hide_drives", fallback="").split(",")
HIDDEN_DRIVES = [d.strip().upper() for d in HIDDEN_DRIVES if d.strip()]

# HTTP timeout configuration (configurable via config.ini)
HTTP_TIMEOUT = config.getfloat("network", "http_timeout", fallback=5.0)

# Temperature cache TTL from config
TEMPERATURE_CACHE_TTL = config.getint("cache", "temperature_ttl", fallback=10)

# Server configuration from config.ini
DEBUG_MODE = config.getboolean("server", "debug_mode", fallback=False)
# Security: Never allow debug mode in production regardless of config file
if DEBUG_MODE and not os.environ.get("CTOP_ALLOW_DEBUG"):
    logger.warning(
        "Debug mode requested via config but security policy disables it. "
        "Set CTOP_ALLOW_DEBUG=1 env var to override."
    )
    DEBUG_MODE = False
RATE_LIMIT = max(config.getint("server", "rate_limit", fallback=0), 60)
SERVER_PORT = config.getint("server", "port", fallback=18082)

# LibreHardwareMonitor URL (configurable via config.ini)
LHM_PORT = config.getint("monitoring", "lhm_port", fallback=8085)
LHM_URL = f"http://localhost:{LHM_PORT}/data.json"


# Temp cache for temperature data (stores raw sensor list with unit stripped)
temperature_cache = None
temperature_cache_time = 0

# Rate limiting storage: {ip: [timestamps]}
rate_limit_store = defaultdict(list)

# Thread locks for cache and rate limiting
_cache_lock = threading.Lock()
_rate_lock = threading.Lock()
# Dedicated lock to protect NVML reference count from concurrent init/shutdown races
_nvml_count_lock = threading.Lock()


def rate_limit_decorator(f):
    """Decorator to limit API requests per IP address"""
    if RATE_LIMIT <= 0:
        return f

    @wraps(f)
    def decorated_function(*args, **kwargs):
        client_ip = request.remote_addr
        current_time = time()

        # Clean old timestamps (older than 60 seconds) and check limit (thread-safe)
        with _rate_lock:
            rate_limit_store[client_ip] = [
                ts for ts in rate_limit_store[client_ip] if current_time - ts < 60
            ]

            # Check if limit exceeded
            if len(rate_limit_store[client_ip]) >= RATE_LIMIT:
                retry_after = (
                    60 - (current_time - rate_limit_store[client_ip][-1])
                    if rate_limit_store[client_ip]
                    else 60
                )
                return jsonify(
                    {
                        "error": "Rate limit exceeded",
                        "message": f"Too many requests. Please wait {retry_after:.0f}s",
                    }
                ), 429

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
        if "Text" in node and "Value" in node:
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

    # Check if cache is still valid (thread-safe)
    with _cache_lock:
        if (
            temperature_cache is not None
            and (current_time - temperature_cache_time) < TEMPERATURE_CACHE_TTL
        ):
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
                value_str = str(node.get("Value", ""))
                # Match both °C and □C (encoding issue with some sensors)
                if "°C" not in value_str and "□C" not in value_str:
                    continue
                # Strip unit suffix, convert to float for template formatting
                clean_val = value_str.replace("°C", "").replace("□C", "")
                try:
                    float_val = float(clean_val)
                except ValueError:
                    continue
                temps.append(
                    {
                        "name": node["Text"],  # Keep original LHM name intact
                        "value": float_val,
                    }
                )

            # Update cache (thread-safe)
            with _cache_lock:
                temperature_cache = temps
                temperature_cache_time = current_time

            logger.debug(f"Fetched from LHM, cached {len(temps)} temperature sensors")
            return temps, "LibreHardwareMonitor"
    except Exception as e:
        logger.warning(f"Failed to fetch LHM temperatures: {e}")

    return None, None


def is_kindle_browser():
    """Detect Kindle browser by User-Agent string"""
    ua = request.headers.get("User-Agent", "").lower()
    return "kindle" in ua or "silk" in ua


@app.route("/")
@rate_limit_decorator
def index():
    """Render the HTML dashboard. Auto-redirect to /kindle if Kindle detected."""
    if is_kindle_browser():
        return render_template("kindle_dashboard.html", **_build_kindle_data())
    return render_template("dashboard.html")


@app.route("/kindle")
@rate_limit_decorator
def kindle():
    """Kindle-optimized dashboard (B&W e-ink, monospace, compact)"""
    if not is_kindle_browser():
        # Still serve it to non-Kindle browsers — user may want preview
        pass
    return render_template("kindle_dashboard.html", **_build_kindle_data())


def _build_kindle_data():
    """Build all data dicts needed by kindle template — calls shared collectors directly."""
    import time as _time

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Collect data directly from shared functions (no circular HTTP calls)
    def _try(collector, label):
        try:
            return collector(), True
        except Exception:
            logger.warning(f"Kindle template: failed to collect {label}")
            return {}, False

    pc_data, pc_ok = _try(_collect_pc_stats, "pc")
    gpu_raw, gpu_ok = _try(_collect_gpu_stats, "gpu")
    temp_raw, temp_ok = _try(_collect_temperatures, "temps")
    dr_data, dr_ok = _try(_collect_drives, "drives")
    net_data, net_ok = _try(_collect_network_drives, "net_drives")

    return {
        "pc_data": pc_data,
        "gpu_raw": gpu_raw,
        "temp_raw": temp_raw,
        "dr_data": dr_data,
        "net_data": net_data,
        "pc_ok": pc_ok,
        "gpu_ok": gpu_ok,
        "temp_ok": temp_ok,
        "dr_ok": dr_ok,
        "net_ok": net_ok,
        "timestamp": timestamp,
        "refresh_url": "/kindle?r=" + str(int(_time.time())),
    }


def _collect_pc_stats():
    """Collect PC specs (CPU, memory, disk, OS, uptime). Returns plain dict."""
    try:
        cpu_count = psutil.cpu_count(logical=True)
        cpu_physical = psutil.cpu_count(logical=False) or 0

        boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.datetime.now() - boot_time

        mem = psutil.virtual_memory()
        disk_usage = psutil.disk_usage(".")

        # Get CPU usage percentage (interval=0 for non-blocking snapshot)
        cpu_percent = psutil.cpu_percent(interval=0)

        cpu_freq_data = psutil.cpu_freq()

        return {
            "cpu": {
                "physical_cores": cpu_physical,
                "logical_cores": cpu_count,
                "frequency_mhz": cpu_freq_data._asdict() if cpu_freq_data else None,
                "percent": cpu_percent,
            },
            "memory": {
                "total_gb": round(mem.total / (1024**3), 2),
                "available_gb": round(mem.available / (1024**3), 2),
                "used_gb": round(mem.used / (1024**3), 2),
                "percent": mem.percent,
            },
            "disk": {
                "total_gb": round(disk_usage.total / (1024**3), 2),
                "used_gb": round(disk_usage.used / (1024**3), 2),
                "free_gb": round(disk_usage.free / (1024**3), 2),
                "percent": disk_usage.percent,
            },
            "os": {
                "system": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "hostname": socket.gethostname(),
            },
            "uptime_seconds": int(uptime.total_seconds()),
            "boot_time": boot_time.isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to collect PC stats: {e}")
        return {
            "error": str(e),
            "message": "Failed to collect PC stats. Check logs for details.",
        }


@app.route("/api/pc")
@rate_limit_decorator
def api_pc():
    """PC specs and details endpoint."""
    return _collect_pc_stats()


def _collect_gpu_stats():
    """Collect NVIDIA GPU specs via NVML. Returns plain dict."""
    if not NVML_AVAILABLE:
        return {
            "error": "NVIDIA GPU library not installed",
            "message": "Install nvidia-ml-py to get NVIDIA GPU stats",
        }

    try:
        _nvml_init()

        device_count = pynvml.nvmlDeviceGetCount()
        gpus = []

        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)

            gpu_name = pynvml.nvmlDeviceGetName(handle)
            if isinstance(gpu_name, bytes):
                gpu_name = gpu_name.decode("utf-8")

            gpu_info = {
                "index": i,
                "name": gpu_name,
                "memory": {},
                "temperature": {},
                "utilization": {},
                "power": {},
            }

            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu_info["memory"] = {
                "total_mb": mem_info.total // (1024**2),
                "free_mb": mem_info.free // (1024**2),
                "used_mb": mem_info.used // (1024**2),
            }

            gpu_info["temperature"]["gpu"] = pynvml.nvmlDeviceGetTemperature(
                handle, pynvml.NVML_TEMPERATURE_GPU
            )

            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_info["utilization"] = {"gpu": util.gpu, "memory": util.memory}

            try:
                power = pynvml.nvmlDeviceGetPowerUsage(handle)
                gpu_info["power"]["watts"] = round(power / 1000, 2)
            except Exception:
                pass

            gpus.append(gpu_info)

        return {"count": device_count, "gpus": gpus}
    except Exception as e:
        logger.error(f"Failed to collect GPU stats: {e}")
        return {
            "error": str(e),
            "message": "Failed to collect GPU stats. Check logs for details.",
        }
    finally:
        _nvml_shutdown()


@app.route("/api/gpu")
@rate_limit_decorator
def api_gpu():
    """NVIDIA GPU specs and details endpoint."""
    return _collect_gpu_stats()


def _collect_temperatures():
    """Collect CPU/GPU temperatures from LHM and NVML. Returns plain dict."""
    temps, source = get_cached_temperatures()

    gpu_temp = None
    nvml_error = None
    if NVML_AVAILABLE:
        try:
            _nvml_init()
            device_count = pynvml.nvmlDeviceGetCount()
            if device_count > 0:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                gpu_temp = pynvml.nvmlDeviceGetTemperature(
                    handle, pynvml.NVML_TEMPERATURE_GPU
                )
        except Exception as e:
            nvml_error = str(e)
            logger.warning(f"Failed to fetch GPU temperature from NVML: {e}")
        finally:
            _nvml_shutdown()

    source_info = []
    if source and source != "None":
        source_info.append(f"{source} (temps: {len(temps) if temps else 0})")
    if nvml_error:
        source_info.append(f"NVML (error: {nvml_error})")
    elif gpu_temp is not None:
        source_info.append("NVML (GPU temp available)")

    return {
        "source": source or "None",
        "source_details": " | ".join(source_info)
        if source_info
        else "No temperature sources available",
        "hardware_monitor_temps": temps if temps else [],
        "nvidia_nvml": {"gpu_temperature_celsius": gpu_temp}
        if gpu_temp is not None
        else None,
        "note": "Enable Remote Web Server in LibreHardwareMonitor (port 8085)",
    }


@app.route("/api/temperatures")
@rate_limit_decorator
def api_temperatures():
    """CPU and GPU temperatures endpoint."""
    return _collect_temperatures()


def _collect_drives():
    """Collect local drive specs (disk usage, I/O). Returns plain dict."""
    try:
        partitions = psutil.disk_partitions(all=True)

        drives = []
        for partition in partitions:
            device_letter = partition.device.replace("\\", "").replace(":", "").upper()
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
                    "percent": usage.percent,
                }

                try:
                    io_stats = psutil.disk_io_counters(perdisk=True)
                    if io_stats:
                        # Convert \\.\PHYSICALDRIVE0 → PhysicalDrive0 for psutil key
                        if partition.device.startswith("\\\\.\\"):
                            drive_num = "".join(
                                c for c in partition.device if c.isdigit()
                            )
                            dev_key = f"PhysicalDrive{drive_num}"
                        else:
                            dev_key = partition.device.replace("\\", "").replace(
                                ":", ""
                            )
                        io_dev = io_stats.get(dev_key, {})
                        drive_info["read_bytes"] = getattr(io_dev, "read_bytes", 0)
                        drive_info["write_bytes"] = getattr(io_dev, "write_bytes", 0)
                except Exception:
                    pass

                drives.append(drive_info)
            except Exception:
                continue

        io_counters = psutil.disk_io_counters() or {}

        return {
            "partitions": drives,
            "total_read_bytes": getattr(io_counters, "read_bytes", 0),
            "total_write_bytes": getattr(io_counters, "write_bytes", 0),
        }
    except Exception as e:
        return {"error": str(e), "message": "Failed to collect drive stats"}


@app.route("/api/drives")
@rate_limit_decorator
def api_drives():
    """Disk drive specs and details endpoint."""
    return _collect_drives()


def _collect_network_drives():
    """Collect mapped network drives with UNC paths. Returns plain dict."""
    try:
        network_drives = []

        partitions = psutil.disk_partitions(all=True)
        for partition in partitions:
            if "remote" in partition.opts.lower():
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    network_drives.append(
                        {
                            "drive_letter": partition.device.upper(),
                            "mountpoint": partition.mountpoint,
                            "unc_path": partition.device,
                            "status": "connected",
                            "total_gb": round(usage.total / (1024**3), 2),
                            "used_gb": round(usage.used / (1024**3), 2),
                            "free_gb": round(usage.free / (1024**3), 2),
                            "percent": usage.percent,
                        }
                    )
                except Exception:
                    network_drives.append(
                        {
                            "drive_letter": partition.device.upper(),
                            "mountpoint": partition.mountpoint,
                            "unc_path": partition.device,
                            "status": "connected",
                            "error": "Unable to get usage stats",
                        }
                    )

        if not network_drives:
            try:
                key_path = (
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\MapNumber"
                )
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    index = 0
                    while True:
                        try:
                            drive_letter, remote_path, _ = winreg.EnumValue(key, index)
                            drive_num = int(drive_letter[-1]) + 1
                            network_drives.append(
                                {
                                    "drive_letter": f"{chr(65 + drive_num - 1)}:",
                                    "unc_path": remote_path,
                                    "status": "connected",
                                }
                            )
                            index += 1
                        except OSError:
                            break
            except (FileNotFoundError, OSError):
                pass

        return {"drives": network_drives, "count": len(network_drives)}
    except Exception as e:
        logger.error(f"Failed to collect network drive info: {e}")
        return {"error": str(e), "message": "Failed to collect network drive info"}


@app.route("/api/network-drives")
@rate_limit_decorator
def api_network_drives():
    """Connected network drives endpoint."""
    return _collect_network_drives()


@app.route("/api/all")
@rate_limit_decorator
def api_all():
    """
    Batch endpoint - returns all PC statistics in a single request

    Returns:
        dict: Combined PC, GPU, temperatures, drives, and network drives data
    """
    try:
        # Collect all data directly from collectors (not route functions to avoid Response objects)
        pc_data = _collect_pc_stats()
        gpu_data = _collect_gpu_stats()
        temp_data = _collect_temperatures()
        drives_data = _collect_drives()
        network_data = _collect_network_drives()

        return {
            "timestamp": datetime.datetime.now().isoformat(),
            "pc": pc_data
            if not isinstance(pc_data, dict) or "error" not in pc_data
            else None,
            "gpu": gpu_data
            if not isinstance(gpu_data, dict) or "error" not in gpu_data
            else None,
            "temperatures": temp_data
            if not isinstance(temp_data, dict) or "error" not in temp_data
            else None,
            "drives": drives_data
            if not isinstance(drives_data, dict) or "error" not in drives_data
            else None,
            "network_drives": network_data
            if not isinstance(network_data, dict) or "error" not in network_data
            else None,
        }
    except Exception as e:
        logger.error(f"Failed to collect all stats: {e}")
        return {"error": str(e), "message": "Failed to collect all statistics"}


@app.route("/health")
def health_check():
    """Health check endpoint for load balancers and monitoring."""
    return {"status": "ok", "timestamp": datetime.datetime.now().isoformat()}


@app.after_request
def set_security_headers(response):
    """Add security headers to every HTTP response."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def main():
    """Entry point for uv run app.py"""
    print("Starting PC Statistics Web Server...")
    print(f"Visit http://localhost:{SERVER_PORT} for the dashboard")
    app.run(debug=DEBUG_MODE, host="0.0.0.0", port=SERVER_PORT)


if __name__ == "__main__":
    main()
