#!/usr/bin/env python3
import json, socket, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

def get_own_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); ip = s.getsockname()[0]
    except: ip = "127.0.0.1"
    finally: s.close()
    return ip

def get_subnet(): return ".".join(get_own_ip().split(".")[:3]) + "."

def ping(ip):
    try: return subprocess.run(["ping", "-c", "1", "-W", "1", ip], capture_output=True, timeout=2).returncode == 0
    except: return False

def check_port(ip, port, timeout=2):
    try:
        with socket.create_connection((ip, port), timeout=timeout): return True
    except: return False

def scan():
    subnet = get_subnet(); print(f"Scanning {subnet}0/24 ...")
    alive = []
    with ThreadPoolExecutor(max_workers=50) as ex:
        futures = {ex.submit(ping, f"{subnet}{i}"): i for i in range(1, 255)}
        for f in as_completed(futures):
            if f.result(): alive.append(f"{subnet}{futures[f]}")
    print(f"Found {len(alive)} alive hosts"); return alive

def discover():
    alive = scan()
    config_path = Path(__file__).parent.parent / "cluster_config.json"
    config = json.load(open(config_path)) if config_path.exists() else {}
    config["submaster_ip"] = None; config["workers"] = []
    print("\nChecking Workhorse services...")
    for ip in alive:
        if check_port(ip, 9000): config["submaster_ip"] = ip; print(f"  SubMaster: {ip}:9000")
        if check_port(ip, 9001): config["workers"].append(ip); print(f"  Worker: {ip}:9001")
    with open(config_path, "w") as f: json.dump(config, f, indent=2)
    print(f"\nConfig saved"); return config

if __name__ == "__main__": discover()