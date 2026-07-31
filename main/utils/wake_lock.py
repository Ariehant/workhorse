#!/usr/bin/env python3
import subprocess, threading, time, logging
from typing import Optional

logger = logging.getLogger("workhorse.wake_lock")

class WakeLock:
    def __init__(self, reason: str = "Workhorse task"): self.reason = reason; self._process = None; self._active = False; self._lock = threading.Lock()
    def _check(self) -> bool:
        try: return subprocess.run(["which", "systemd-inhibit"], capture_output=True, timeout=2).returncode == 0
        except: return False
    def acquire(self) -> bool:
        with self._lock:
            if self._active: return True
            if not self._check(): return False
            try:
                self._process = subprocess.Popen(["systemd-inhibit", "--what=idle:sleep:shutdown", f"--why={self.reason}", "--who=workhorse", "--mode=block", "sleep", "infinity"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(0.5)
                if self._process.poll() is None: self._active = True; return True
                return False
            except: return False
    def release(self):
        with self._lock:
            if not self._active: return
            try:
                if self._process and self._process.poll() is None: self._process.terminate(); self._process.wait(timeout=5)
            except: pass
            self._process = None; self._active = False
    def __enter__(self): self.acquire(); return self
    def __exit__(self, *args): self.release()

class WakeLockManager:
    def __init__(self, component: str = "worker"): self.component = component; self.locks = {}; self._thread = None; self._stop = threading.Event()
    def start_monitor(self, check_condition, interval: float = 30):
        if self._thread and self._thread.is_alive(): return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(check_condition, interval), daemon=True); self._thread.start()
    def _loop(self, check_condition, interval):
        lock = self.get_lock("main")
        while not self._stop.is_set():
            try:
                if check_condition() and not lock.is_active: lock.acquire()
                elif not check_condition() and lock.is_active: lock.release()
            except: pass
            self._stop.wait(interval)
    def stop_monitor(self): self._stop.set();
    def get_lock(self, name: str) -> WakeLock:
        if name not in self.locks: self.locks[name] = WakeLock(reason=f"Workhorse {self.component}: {name}")
        return self.locks[name]
    def release_all(self):
        for lock in self.locks.values(): lock.release()