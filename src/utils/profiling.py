"""Small helpers to measure time and memory on this laptop (Phase 9, resource experiments).

Usage:
    sw = Stopwatch()
    with sw.stage("retrieve"):
        hits = retriever.search(query, "router")
    with sw.stage("generate"):
        answer = provider.generate(prompt)
    sw.summary()        # {"retrieve": {"n": .., "p50_s": .., "p95_s": .., "total_s": ..}, ...}
"""
from __future__ import annotations

import platform
import statistics
import time
from collections import defaultdict
from contextlib import contextmanager
from importlib import metadata

import psutil


def percentile(values: list[float], q: float) -> float:
    """The q-th percentile (0-100) with linear interpolation, the same as numpy's default."""
    if not values:
        return float("nan")
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q / 100
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


class Stopwatch:
    """Collects the duration of every run of every named stage."""

    def __init__(self) -> None:
        self.times: dict[str, list[float]] = defaultdict(list)

    @contextmanager
    def stage(self, name: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            self.times[name].append(time.perf_counter() - start)

    def summary(self) -> dict[str, dict[str, float]]:
        """p50 and p95 per stage: p50 is the typical case, p95 the slow tail a user notices."""
        return {name: {"n": len(v), "p50_s": round(statistics.median(v), 3),
                       "p95_s": round(percentile(v, 95), 3), "total_s": round(sum(v), 1)}
                for name, v in self.times.items()}


def rss_mb() -> float:
    """Memory this Python process uses right now (resident set size), in MB."""
    return round(psutil.Process().memory_info().rss / 2**20, 1)


def peak_rss_mb() -> float | None:
    """Highest memory this process has used so far, in MB (Windows reports it; elsewhere None)."""
    info = psutil.Process().memory_info()
    peak = getattr(info, "peak_wset", None)          # Windows only
    return round(peak / 2**20, 1) if peak else None


def cpu_name() -> str:
    """The CPU's marketing name. platform.processor() only gives "AMD64 Family 23 ..." on Windows,
    so the name is read from the Windows registry there."""
    if platform.system() == "Windows":
        import winreg
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    return platform.processor()


def os_name() -> str:
    """Python reports Windows 11 as "Windows 10"; Windows 11 is build 22000 or higher."""
    if platform.system() == "Windows":
        build = int(platform.version().split(".")[-1])
        return f"Windows {'11' if build >= 22000 else '10'} (build {platform.version()})"
    return f"{platform.system()} {platform.release()}"


def hardware_info(packages: tuple[str, ...] = ("torch", "transformers", "sentence-transformers",
                                                "faiss-cpu", "streamlit")) -> dict:
    """The machine and software the results were measured on (reported in the report)."""
    mem = psutil.virtual_memory()
    freq = psutil.cpu_freq()
    return {
        "cpu": cpu_name(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "cpu_max_mhz": round(freq.max) if freq else None,
        "ram_total_gb": round(mem.total / 2**30, 1),
        "ram_available_gb_at_start": round(mem.available / 2**30, 1),
        "os": os_name(),
        "python": platform.python_version(),
        "packages": {p: metadata.version(p) for p in packages},
    }
