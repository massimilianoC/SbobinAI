"""Hardware probes: ``llama-server --list-devices``, NVIDIA presence and CPU core count."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..application.backend_select import DeviceListing, find_executable, parse_devices
from .process import hidden_process

LIST_DEVICES_TIMEOUT = 30.0


def list_devices(runtime_dir: Path, timeout: float = LIST_DEVICES_TIMEOUT) -> DeviceListing:
    """Run ``llama-server --list-devices`` of a runtime; failures become ``error`` text.

    The environment is inherited, so ``CUDA_VISIBLE_DEVICES`` and ``GGML_VK_VISIBLE_DEVICES``
    hide devices exactly as they do for the real server (useful to simulate a missing GPU).
    """
    executable = find_executable(runtime_dir)
    if executable is None:
        return DeviceListing(error="llama-server executable missing")
    try:
        result = subprocess.run(
            [str(executable), "--list-devices"],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(runtime_dir),
            errors="replace",
            **hidden_process(),
        )
    except subprocess.TimeoutExpired:
        return DeviceListing(error=f"--list-devices timed out after {timeout:g} s")
    except OSError as exc:
        return DeviceListing(error=f"--list-devices could not run ({type(exc).__name__})")
    if result.returncode != 0:
        return DeviceListing(error=f"--list-devices failed (exit {result.returncode})")
    return DeviceListing(
        devices=parse_devices((result.stdout or "") + "\n" + (result.stderr or ""))
    )


def nvidia_gpu_present(timeout: float = 15.0) -> bool:
    """True when ``nvidia-smi -L`` lists at least one GPU."""
    located = shutil.which("nvidia-smi")
    if located is None:
        return False
    try:
        result = subprocess.run(
            [located, "-L"],
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            **hidden_process(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and "GPU " in (result.stdout or "")


def physical_cores() -> int | None:
    """Physical CPU cores on Windows, performance cores on macOS (None elsewhere)."""
    if sys.platform == "darwin":
        for key in ("hw.perflevel0.physicalcpu", "hw.physicalcpu"):
            try:
                result = subprocess.run(
                    ["/usr/sbin/sysctl", "-n", key], capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0 and int(result.stdout) > 0:
                    return int(result.stdout)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                continue
        return None
    if sys.platform != "win32":
        return None
    try:
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        length = ctypes.c_ulong(0)
        # RelationProcessorCore = 0; the first call reports the buffer size.
        kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(length))
        buffer = ctypes.create_string_buffer(length.value)
        if not kernel32.GetLogicalProcessorInformationEx(0, buffer, ctypes.byref(length)):
            return None
        offset = count = 0
        raw = buffer.raw
        while offset < length.value:
            size = int.from_bytes(raw[offset + 4 : offset + 8], "little")
            if size <= 0:
                return None
            count += 1
            offset += size
        return count or None
    except (OSError, AttributeError, ValueError):
        return None


def cpu_limit(cgroup: Path = Path("/sys/fs/cgroup")) -> int | None:
    """CPUs this process may use on Linux (affinity and container quota); None when unknown."""
    if not sys.platform.startswith("linux"):
        return None
    limits = [len(os.sched_getaffinity(0))]
    try:
        quota, period = (cgroup / "cpu.max").read_text(encoding="ascii").split()
        if quota != "max":
            limits.append(max(1, int(quota) // int(period)))
    except (OSError, ValueError, ZeroDivisionError):
        pass  # no cgroup v2 quota: the affinity alone counts
    return min(limits)


def default_cpu_threads() -> int:
    """Threads for CPU inference: physical cores, else half the logical processors.

    Never more than the CPUs a container may use: extra threads only wait for each other.
    """
    threads = physical_cores() or max(1, (os.cpu_count() or 2) // 2)
    return min(threads, cpu_limit() or threads)
