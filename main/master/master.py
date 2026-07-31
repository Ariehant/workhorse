#!/usr/bin/env python3
"""Workhorse Master Dashboard."""

import json, socket, sys
from pathlib import Path
from datetime import datetime
import psutil, requests
from flask import Flask, jsonify, render_template, request, Response
from flask_compress import Compress

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.logging_setup import setup_logging
from utils.metrics import get_metrics, start_metrics_updater
from utils.wake_lock import WakeLockManager
from auth import auth_manager, login_required, verify_credentials

CONFIG_PATH = Path(__file__).parent.parent / "cluster_config.json"
with open(CONFIG_PATH) as f:
    config = json.load(f)

SUBM_HOST = config["submaster_ip"]
SUBM_PORT = config["submaster_port"]
SECRET = config["secret"]

logger = setup_logging("master", str(Path(__file__).parent.parent / "logs"))
app = Flask(__name__)
Compress(app)
wake_manager = WakeLockManager("master")

def api_call(action: str, **kwargs) -> dict:
    try:
        payload = {"secret": SECRET, "action": action, **kwargs}
        r = requests.post(f"http://{SUBM_HOST}:{SUBM_PORT}/api", json=payload, timeout=10)
        return r.json()
    except Exception as e:
        return {"error": str(e)}

@app.route("/")
def dashboard():
    return render_template("dashboard.html")

@app.route("/api/status")
def cluster_status():
    status = api_call("cluster_status")
    status["local"] = {
        "cpu": psutil.cpu_percent(),
        "ram": psutil.virtual_memory().percent,
        "hostname": socket.gethostname(),
    }
    return jsonify(status)

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing credentials"}), 400
    user = verify_credentials(data.get("username", ""), data.get("password", ""))
    if user:
        token = auth_manager.generate_token(user["username"], user["role"])
        return jsonify({"token": token, "username": user["username"], "role": user["role"]})
    return jsonify({"error": "Invalid credentials"}), 401

@app.route("/api/submit", methods=["POST"])
@login_required
def submit_job():
    data = request.get_json()
    if not data or "command" not in data:
        return jsonify({"error": "Missing command"}), 400
    result = api_call("submit_job",
        command=data["command"],
        gpu_required=data.get("gpu", False),
        split_across_workers=data.get("split", False),
        priority=data.get("priority", 5),
        dependency_job_id=data.get("dependency"))
    logger.info("job_submitted", user=request.user, command=data["command"][:80])
    return jsonify(result)

@app.route("/api/job/<job_id>")
def job_status(job_id):
    return jsonify(api_call("job_status", job_id=job_id))

@app.route("/api/cancel/<job_id>", methods=["DELETE"])
@login_required
def cancel_job(job_id):
    return jsonify(api_call("cancel_job", job_id=job_id))

@app.route("/api/retry/<job_id>", methods=["POST"])
@login_required
def retry_job(job_id):
    return jsonify(api_call("retry_job", job_id=job_id))

@app.route("/api/metrics")
def metrics():
    return Response(get_metrics(), mimetype="text/plain")

@app.route("/health")
def health():
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})

if __name__ == "__main__":
    start_metrics_updater()
    wake_manager.start_monitor(
        check_condition=lambda: api_call("cluster_status").get("queue_length", 0) > 0,
        interval=30)
    print(f"\nDashboard: http://localhost:5000\n")
    app.run(host="0.0.0.0", port=5000, debug=False)