#!/usr/bin/env python3
"""Workhorse SubMaster – i7 + GPU."""

import http.server, json, os, re, sqlite3, subprocess, sys, threading, time, urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List
import GPUtil, psutil

sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.logging_setup import setup_logging
from utils.metrics import *
from utils.wake_lock import WakeLockManager
from gpu_pool import GPUMemoryPool
from dlq import DeadLetterQueue

PORT = 9000
BASE_DIR = Path.home() / "workhorse"
WORK_DIR = BASE_DIR / "work"
RESULTS_DIR = BASE_DIR / "results"
DB_PATH = Path(__file__).parent / "queue.db"
WORK_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

with open(BASE_DIR / "cluster_config.json") as f:
    _cfg = json.load(f)
SECRET = _cfg.get("secret", "workhorse-secret")

logger = setup_logging("submaster", str(BASE_DIR / "logs"))
gpu_pool = GPUMemoryPool()
dlq = DeadLetterQueue(str(BASE_DIR / "dlq"))
wake_manager = WakeLockManager("submaster")

def init_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
        job_id TEXT PRIMARY KEY, command TEXT, priority INTEGER,
        gpu_required INTEGER, split_across_workers INTEGER,
        status TEXT, stdout TEXT, stderr TEXT,
        progress REAL DEFAULT 0, eta_seconds REAL,
        dependency_job_id TEXT, retry_count INTEGER DEFAULT 0,
        created_at TEXT, started_at TEXT, completed_at TEXT)""")
    conn.commit(); conn.close()

def save_job(job):
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("INSERT OR REPLACE INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (job.job_id, job.command, job.priority, int(job.gpu_required),
         int(job.split_across_workers), job.status, job.stdout, job.stderr,
         job.progress, job.eta_seconds, job.dependency_job_id,
         job.retry_count, job.created_at, job.started_at, job.completed_at))
    conn.commit(); conn.close()

def load_jobs():
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute("SELECT * FROM jobs WHERE status IN ('queued','running','retrying') ORDER BY priority DESC, created_at ASC").fetchall()
    conn.close()
    for row in rows:
        job = Job(job_id=row[0], command=row[1], priority=row[2],
                  gpu_required=bool(row[3]), split_across_workers=bool(row[4]),
                  status=row[5], stdout=row[6] or "", stderr=row[7] or "",
                  progress=row[8] or 0, eta_seconds=row[9],
                  dependency_job_id=row[10], retry_count=row[11] or 0,
                  created_at=row[12] or "", started_at=row[13] or "",
                  completed_at=row[14] or "")
        jobs[job.job_id] = job
        if job.status in ("queued", "retrying"):
            job_queue.append(job.job_id)

class JobStatus(str, Enum):
    QUEUED = "queued"; RUNNING = "running"; COMPLETED = "completed"
    FAILED = "failed"; CANCELLED = "cancelled"; PARTIAL = "partial"; RETRYING = "retrying"

class SubTaskStatus(str, Enum):
    PENDING = "pending"; RUNNING = "running"; COMPLETED = "completed"
    FAILED = "failed"; RETRYING = "retrying"

@dataclass
class SubTask:
    task_id: str; command: str; assigned_worker: Optional[str] = None
    status: str = "pending"; stdout: str = ""; stderr: str = ""
    progress: float = 0.0; started_at: Optional[str] = None
    completed_at: Optional[str] = None; attempt: int = 1; max_attempts: int = 3

@dataclass
class Job:
    job_id: str; command: str; priority: int = 5
    gpu_required: bool = False; split_across_workers: bool = False
    status: str = "queued"; sub_tasks: List[SubTask] = field(default_factory=list)
    stdout: str = ""; stderr: str = ""; progress: float = 0.0
    eta_seconds: Optional[float] = None; created_at: str = ""
    started_at: Optional[str] = None; completed_at: Optional[str] = None
    dependency_job_id: Optional[str] = None; retry_count: int = 0
    max_retries: int = 3; queue_position: int = 0

jobs: dict[str, Job] = {}
job_queue: list[str] = []
running_jobs: list[str] = []
job_lock = threading.Lock()

class WorkerRegistry:
    def __init__(self): self.workers = {}; self.lock = threading.Lock()
    def heartbeat(self, ip, info):
        with self.lock:
            for wid, w in self.workers.items():
                if w["ip"] == ip: w["last_seen"] = time.time(); w["status"] = "online"; w.update(info); return wid
            wid = f"worker_{len(self.workers)+1:02d}"
            self.workers[wid] = {"ip": ip, "status": "online", "last_seen": time.time(), "current_task": None, "tasks_done": 0, **info}
            return wid
    def online_workers(self):
        now = time.time()
        with self.lock: return [wid for wid, w in self.workers.items() if now - w["last_seen"] < 15]
    def idle_workers(self):
        now = time.time(); idle = []
        with self.lock:
            for wid, w in self.workers.items():
                if now - w["last_seen"] < 15 and w["current_task"] is None: idle.append(wid)
        return idle
    def assign(self, wid, task_id):
        with self.lock:
            if wid in self.workers: self.workers[wid]["current_task"] = task_id
    def complete(self, wid):
        with self.lock:
            if wid in self.workers: self.workers[wid]["tasks_done"] += 1; self.workers[wid]["current_task"] = None
    def summary(self):
        now = time.time()
        with self.lock:
            return {wid: {"ip": w["ip"], "status": "online" if now - w["last_seen"] < 15 else "offline",
                    "last_seen": round(now - w["last_seen"], 1), "current_task": w["current_task"],
                    "tasks_done": w["tasks_done"], "hostname": w.get("hostname", "")} for wid, w in self.workers.items()}

registry = WorkerRegistry()

def generate_id(): return f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(4).hex()}"

class ProgressParser:
    @staticmethod
    def parse(command: str, stdout: str) -> float:
        if "blender" in command.lower():
            match = re.search(r'Fra:(\d+)', stdout)
            if match:
                total_match = re.search(r'-f\s+\d+\.\.(\d+)', command)
                if total_match: return (int(match.group(1)) / int(total_match.group(1))) * 100
        epoch_match = re.search(r'Epoch\s+(\d+)/(\d+)', stdout)
        if epoch_match: return (int(epoch_match.group(1)) / int(epoch_match.group(2))) * 100
        pct_match = re.search(r'(\d+)%', stdout)
        if pct_match: return float(pct_match.group(1))
        return 0.0

def split_command(command: str, num_parts: int) -> list:
    cmds = []
    if "blender" in command.lower():
        match = re.search(r'-f\s+(\d+)\.\.(\d+)', command)
        if match:
            start, end = int(match.group(1)), int(match.group(2))
            total = end - start + 1; per = max(1, total // num_parts)
            base = re.sub(r'-f\s+\d+\.\.\d+', '', command).strip()
            for i in range(num_parts):
                s = start + i * per; e = min(end, s + per - 1) if i < num_parts - 1 else end
                if s <= e: cmds.append(f"{base} -f {s}..{e}")
            return cmds
    for i in range(num_parts): cmds.append(f"WORKER_ID={i} {command} --chunk {i}/{num_parts}")
    return cmds

def execute_local(cmd: str) -> dict:
    try:
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=86400)
        return {"success": proc.returncode == 0, "stdout": proc.stdout[-10000:], "stderr": proc.stderr[-10000:]}
    except: return {"success": False, "stdout": "", "stderr": "Error"}

def execute_on_worker(worker_ip: str, cmd: str) -> dict:
    try:
        data = json.dumps({"command": cmd}).encode()
        req = urllib.request.Request(f"http://{worker_ip}:9001/task", data=data, headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=86400) as resp: return json.loads(resp.read())
    except: return {"success": False, "stdout": "", "stderr": "Error"}

def process_job(job: Job):
    job.status = JobStatus.RUNNING; job.started_at = datetime.now().isoformat()
    save_job(job)
    all_out, all_err, start_time = "", "", time.time()
    
    if job.gpu_required:
        proc = subprocess.Popen(job.command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in iter(proc.stdout.readline, ''):
            all_out += line
            progress = ProgressParser.parse(job.command, line)
            if progress > 0:
                job.progress = progress
                elapsed = time.time() - start_time
                if progress > 1: job.eta_seconds = (elapsed / progress) * (100 - progress)
                save_job(job)
        proc.wait(); all_err += proc.stderr.read()
    
    if job.split_across_workers:
        idle = registry.idle_workers()
        if idle:
            cmds = split_command(job.command, len(idle))
            for i, cmd in enumerate(cmds): job.sub_tasks.append(SubTask(task_id=f"{job.job_id}_sub{i:03d}", command=cmd))
            def worker_runner(st, wid, ip):
                registry.assign(wid, job.job_id)
                for attempt in range(st.max_attempts):
                    st.attempt = attempt + 1
                    result = execute_on_worker(ip, st.command)
                    if result.get('success'): st.status = SubTaskStatus.COMPLETED; st.progress = 100.0; break
                    else: st.status = SubTaskStatus.RETRYING; time.sleep(2 ** attempt)
                else: st.status = SubTaskStatus.FAILED
                registry.complete(wid)
                completed = sum(1 for t in job.sub_tasks if t.status == SubTaskStatus.COMPLETED)
                job.progress = (completed / len(job.sub_tasks)) * 100
                elapsed = time.time() - start_time
                if job.progress > 1: job.eta_seconds = (elapsed / job.progress) * (100 - job.progress)
                save_job(job)
            threads = []
            for st, wid in zip(job.sub_tasks, idle):
                t = threading.Thread(target=worker_runner, args=(st, wid, registry.workers[wid]['ip']))
                t.start(); threads.append(t)
            for t in threads: t.join()
    
    if not job.gpu_required and not job.split_across_workers:
        res = execute_local(job.command); all_out = res['stdout']; all_err = res['stderr']
    
    if all(st.status != SubTaskStatus.FAILED for st in job.sub_tasks):
        job.status = JobStatus.COMPLETED
    elif any(st.status == SubTaskStatus.COMPLETED for st in job.sub_tasks):
        job.status = JobStatus.PARTIAL
    else:
        if job.retry_count < job.max_retries:
            job.status = JobStatus.QUEUED; job.retry_count += 1; job.progress = 0; job_queue.append(job.job_id)
        else: job.status = JobStatus.FAILED; dlq.add(job.job_id, job.command, job.priority, all_err[:500])
    
    job.stdout = all_out[-50000:]; job.stderr = all_err[-50000:]
    job.completed_at = datetime.now().isoformat()
    if job.status == JobStatus.COMPLETED: job.progress = 100.0
    save_job(job)
    with open(RESULTS_DIR / f"{job.job_id}.json", 'w') as f: json.dump({"job_id": job.job_id, "status": job.status, "stdout": all_out[-10000:]}, f)
    with job_lock:
        if job.job_id in running_jobs: running_jobs.remove(job.job_id)

def scheduler_loop():
    while True:
        with job_lock:
            ready = []
            for jid in job_queue:
                job = jobs[jid]
                if job.dependency_job_id:
                    dep = jobs.get(job.dependency_job_id)
                    if not dep or dep.status != JobStatus.COMPLETED: continue
                ready.append(jid)
            if ready:
                ready.sort(key=lambda jid: (jobs[jid].priority, jobs[jid].created_at), reverse=True)
                jid = ready[0]; job_queue.remove(jid); running_jobs.append(jid); job = jobs[jid]
            else: job = None
        if job: process_job(job)
        else: time.sleep(1)

class APIHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length))
        except: self.send_error(400); return
        if data.get("secret") != SECRET: self.send_error(403); return
        action = data.get("action", ""); resp = {}
        
        if action == "heartbeat":
            wid = registry.heartbeat(self.client_address[0], {"hostname": data.get("hostname", ""), "cpu": data.get("cpu", 0)})
            resp = {"worker_id": wid, "online": len(registry.online_workers())}
        elif action == "submit_job":
            jid = generate_id()
            job = Job(job_id=jid, command=data["command"], priority=data.get("priority", 5),
                      gpu_required=data.get("gpu_required", False), split_across_workers=data.get("split_across_workers", False),
                      dependency_job_id=data.get("dependency_job_id"), created_at=datetime.now().isoformat())
            with job_lock: jobs[jid] = job; job_queue.append(jid)
            save_job(job); resp = {"job_id": jid, "status": "queued"}
        elif action == "job_status":
            jid = data.get("job_id")
            with job_lock: job = jobs.get(jid)
            if job: resp = {"job_id": job.job_id, "status": job.status, "progress": round(job.progress, 1),
                            "eta_seconds": round(job.eta_seconds) if job.eta_seconds else None}
            else: resp = {"error": "Not found"}
        elif action == "cancel_job":
            jid = data.get("job_id")
            with job_lock:
                if jid in job_queue: job_queue.remove(jid); jobs[jid].status = JobStatus.CANCELLED; save_job(jobs[jid]); resp = {"status": "cancelled"}
                else: resp = {"error": "Cannot cancel"}
        elif action == "retry_job":
            with job_lock:
                job = jobs.get(data.get("job_id"))
                if job and job.status in (JobStatus.FAILED, JobStatus.PARTIAL):
                    job.status = JobStatus.QUEUED; job.retry_count += 1; job.progress = 0; job_queue.append(job.job_id)
                    save_job(job); resp = {"status": "retrying"}
                else: resp = {"error": "Cannot retry"}
        elif action == "cluster_status":
            gpu_info = {}
            try:
                gpus = GPUtil.getGPUs()
                if gpus: gpu_info = {"free_mb": gpus[0].memoryFree, "total_mb": gpus[0].memoryTotal}
            except: pass
            resp = {"workers": registry.summary(), "queue_length": len(job_queue), "running": len(running_jobs), "gpu": gpu_info}
        
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers(); self.wfile.write(json.dumps(resp).encode())
    def log_message(self, *args): pass

if __name__ == "__main__":
    init_db(); load_jobs()
    wake_manager.start_monitor(check_condition=lambda: len(job_queue) > 0 or len(running_jobs) > 0, interval=10)
    threading.Thread(target=scheduler_loop, daemon=True).start()
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), APIHandler).serve_forever()