#!/usr/bin/env python3
"""Workhorse Worker - i5 machine."""

import http.server, json, os, socket, subprocess, sys, threading, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.logging_setup import setup_logging
from utils.wake_lock import WakeLock

BASE_DIR = Path.home() / "workhorse"
CONFIG_PATH = BASE_DIR / "cluster_config.json"
if CONFIG_PATH.exists():
    with open(CONFIG_PATH) as f: config = json.load(f)
    MASTER_IP = config["submaster_ip"]; MASTER_PORT = config["submaster_port"]
    SECRET = config.get("secret", "workhorse-secret")
else: MASTER_IP = "192.168.1.100"; MASTER_PORT = 9000; SECRET = "workhorse-secret"

WORKER_PORT = 9001; HOSTNAME = socket.gethostname(); CPU_COUNT = os.cpu_count() or 4
logger = setup_logging("worker", str(BASE_DIR / "logs"))
worker_lock = WakeLock(reason=f"Worker {HOSTNAME} executing task")

def heartbeat_loop():
    while True:
        try:
            data = json.dumps({"secret": SECRET, "action": "heartbeat", "hostname": HOSTNAME, "cpu": CPU_COUNT}).encode()
            req = urllib.request.Request(f"http://{MASTER_IP}:{MASTER_PORT}/api", data=data, headers={"Content-Type":"application/json"})
            urllib.request.urlopen(req, timeout=3)
        except: pass
        time.sleep(3)

class TaskHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length))
        except: self.send_error(400); return
        command = data.get("command", "echo done")
        worker_lock.acquire()
        try:
            proc = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=86400)
            resp = {"success": proc.returncode == 0, "stdout": proc.stdout[-10000:] if proc.stdout else "", "stderr": proc.stderr[-10000:] if proc.stderr else ""}
        except: resp = {"success": False, "stdout": "", "stderr": "Error"}
        finally: worker_lock.release()
        self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(json.dumps(resp).encode())
    def log_message(self, *args): pass

if __name__ == "__main__":
    threading.Thread(target=heartbeat_loop, daemon=True).start()
    http.server.ThreadingHTTPServer(("0.0.0.0", WORKER_PORT), TaskHandler).serve_forever()