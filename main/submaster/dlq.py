#!/usr/bin/env python3
import json, time
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime

@dataclass
class DeadLetter:
    job_id: str; command: str; original_priority: int; failed_at: str; error: str
    retry_count: int = 0; last_retry_at: Optional[str] = None; status: str = "pending"
    def to_dict(self) -> dict: return self.__dict__

class DeadLetterQueue:
    def __init__(self, storage_path: str = "./dlq"):
        self.storage_path = Path(storage_path); self.storage_path.mkdir(parents=True, exist_ok=True)
        self.letters: dict[str, DeadLetter] = {}; self._load()
    def add(self, job_id: str, command: str, priority: int, error: str):
        self.letters[job_id] = DeadLetter(job_id=job_id, command=command, original_priority=priority, failed_at=datetime.now().isoformat(), error=error); self._save()
    def list_all(self, status: str = None) -> List[DeadLetter]:
        if status: return [l for l in self.letters.values() if l.status == status]
        return list(self.letters.values())
    def retry(self, job_id: str) -> tuple:
        letter = self.letters.get(job_id)
        if not letter: return False, "Not found"
        letter.status = "retrying"; letter.retry_count += 1; letter.last_retry_at = datetime.now().isoformat(); self._save()
        return True, letter.command
    def get_stats(self) -> dict:
        return {"total": len(self.letters), "pending": sum(1 for l in self.letters.values() if l.status == "pending")}
    def _save(self):
        with open(self.storage_path / "dlq.json", "w") as f: json.dump({jid: l.to_dict() for jid, l in self.letters.items()}, f, indent=2)
    def _load(self):
        dlq_file = self.storage_path / "dlq.json"
        if dlq_file.exists():
            with open(dlq_file) as f: self.letters = {jid: DeadLetter(**ld) for jid, ld in json.load(f).items()}