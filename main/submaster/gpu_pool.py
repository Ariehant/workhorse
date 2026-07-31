#!/usr/bin/env python3
import threading, time
from dataclasses import dataclass
from typing import Optional, List
import GPUtil

@dataclass
class GPUMemoryBlock:
    gpu_id: int; offset_mb: int; size_mb: int
    allocated: bool = False; job_id: Optional[str] = None; allocated_at: Optional[float] = None
    @property
    def free(self) -> bool: return not self.allocated

class GPUMemoryPool:
    SLOT_SIZES = [2048, 4096, 8192, 16384]
    def __init__(self, gpu_id: int = 0, reserve_percent: float = 10):
        self.gpu_id = gpu_id; self.blocks: List[GPUMemoryBlock] = []
        self.lock = threading.Lock(); self.allocations: dict[str, List[GPUMemoryBlock]] = {}
        gpu = GPUtil.getGPUs()[gpu_id]; self.total_mb = int(gpu.memoryTotal * (1 - reserve_percent / 100))
        offset = 0
        for size in self.SLOT_SIZES:
            while offset + size <= self.total_mb: self.blocks.append(GPUMemoryBlock(gpu_id, offset, size)); offset += size
        if offset < self.total_mb and self.total_mb - offset >= 1024: self.blocks.append(GPUMemoryBlock(gpu_id, offset, self.total_mb - offset))
    def allocate(self, required_mb: int, job_id: str) -> Optional[GPUMemoryBlock]:
        with self.lock:
            best = None; best_waste = float('inf')
            for block in self.blocks:
                if block.free and block.size_mb >= required_mb:
                    waste = block.size_mb - required_mb
                    if waste < best_waste: best_waste = waste; best = block
            if best:
                best.allocated = True; best.job_id = job_id; best.allocated_at = time.time()
                self.allocations.setdefault(job_id, []).append(best)
                return best
            return None
    def free(self, job_id: str):
        with self.lock:
            if job_id in self.allocations:
                for block in self.allocations[job_id]: block.allocated = False; block.job_id = None; block.allocated_at = None
                del self.allocations[job_id]
    def get_stats(self) -> dict:
        with self.lock:
            total_mb = sum(b.size_mb for b in self.blocks); free_mb = sum(b.size_mb for b in self.blocks if b.free)
            return {"total_mb": total_mb, "free_mb": free_mb, "allocated_mb": total_mb - free_mb, "active_jobs": len(self.allocations)}