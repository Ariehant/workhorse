#!/usr/bin/env python3
from prometheus_client import Counter, Histogram, Gauge, generate_latest
import psutil, GPUtil, threading, time

jobs_submitted = Counter('workhorse_jobs_submitted_total', 'Total jobs submitted', ['priority'])
jobs_completed = Counter('workhorse_jobs_completed_total', 'Total jobs completed', ['status'])
job_duration_seconds = Histogram('workhorse_job_duration_seconds', 'Job duration', buckets=[1,5,10,30,60,300,600,1800,3600])
workers_online = Gauge('workhorse_workers_online', 'Online workers')
worker_tasks_completed = Counter('workhorse_worker_tasks_completed_total', 'Tasks per worker', ['worker_id'])
gpu_utilization = Gauge('workhorse_gpu_utilization_percent', 'GPU utilization %')
gpu_memory_free_mb = Gauge('workhorse_gpu_memory_free_mb', 'Free GPU memory MB')
gpu_memory_total_mb = Gauge('workhorse_gpu_memory_total_mb', 'Total GPU memory MB')
queue_length = Gauge('workhorse_queue_length', 'Jobs in queue')
system_cpu_percent = Gauge('workhorse_system_cpu_percent', 'System CPU %')
system_ram_percent = Gauge('workhorse_system_ram_percent', 'System RAM %')

def update_system_metrics():
    while True:
        system_cpu_percent.set(psutil.cpu_percent()); system_ram_percent.set(psutil.virtual_memory().percent)
        try:
            gpus = GPUtil.getGPUs()
            if gpus:
                g = gpus[0]; gpu_utilization.set(g.load * 100); gpu_memory_free_mb.set(g.memoryFree); gpu_memory_total_mb.set(g.memoryTotal)
        except: pass
        time.sleep(5)

def start_metrics_updater():
    t = threading.Thread(target=update_system_metrics, daemon=True); t.start(); return t

def get_metrics(): return generate_latest()