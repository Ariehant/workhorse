#!/usr/bin/env python3
import json, socket, subprocess
from datetime import datetime
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "cluster_config.json"

def load_config():
    if not CONFIG_PATH.exists(): print("Config not found"); exit(1)
    return json.load(open(CONFIG_PATH))

def check_service(ip, port, timeout=3):
    try:
        with socket.create_connection((ip, port), timeout=timeout): return True
    except: return False

def main():
    config = load_config()
    submaster_ip = config.get("submaster_ip"); workers = config.get("workers", [])
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Health Check")
    issues = []
    if submaster_ip:
        if check_service(submaster_ip, 9000): print(f"  SubMaster {submaster_ip} OK")
        else: issues.append(f"SubMaster OFFLINE"); print("  SubMaster OFFLINE")
    for ip in workers:
        if check_service(ip, 9001): print(f"  Worker {ip} OK")
        else: issues.append(f"Worker {ip} OFFLINE"); print(f"  Worker {ip} OFFLINE")
    if issues: print(f"\n{len(issues)} issues!")
    else: print("\nAll healthy.")

if __name__ == "__main__": main()