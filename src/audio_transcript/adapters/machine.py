"""What this computer offers: system, memory, disk space and graphics hardware."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from ..application.installer import Gpu, Machine
from ..application.resources import current_platform, free_space
from .devices import physical_cores
from .process import hidden_process

# The newest build tools used by a program that setup installs (llama.cpp for Vulkan). Microsoft
# asks for a runtime at least as recent as the build tools.
VISUAL_CPP_MINIMUM = (14, 51)
WEBVIEW2_CLIENT = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def _output(command: list[str], timeout: float = 20) -> str:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            **hidden_process(),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout if result.returncode == 0 else ""


def _memory_bytes() -> int:
    try:
        import psutil

        return int(psutil.virtual_memory().total)
    except Exception:  # psutil is optional outside the package
        return 0


def _nvidia() -> tuple[Gpu, ...]:
    text = _output(["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader,nounits"])
    found = []
    for line in text.splitlines():
        name, _, free = line.rpartition(",")
        try:
            found.append(Gpu(name.strip(), "nvidia", int(float(free)) * 1024 * 1024))
        except ValueError:
            continue
    return tuple(found)


def _windows_adapters() -> tuple[Gpu, ...]:
    text = _output(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "@(Get-CimInstance Win32_VideoController | Select-Object Name) | ConvertTo-Json",
        ]
    )
    try:
        data = json.loads(text)
    except ValueError:
        return ()
    rows = data if isinstance(data, list) else [data]
    found = []
    for row in rows:
        name = str(row.get("Name") or "") if isinstance(row, dict) else ""
        lowered = name.lower()
        for brand in ("nvidia", "amd", "radeon", "intel"):
            if brand in lowered:
                kind = "amd" if brand == "radeon" else brand
                found.append(Gpu(name, kind, None))
                break
    return tuple(found)


def inspect_machine(folder: Path) -> Machine:
    """Read-only checks; ``folder`` is where the installation would go."""
    here = current_platform()
    if sys.platform == "darwin":
        processor = _output(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"]).strip()
        system = f"macOS {platform.mac_ver()[0]}"
        gpus = (Gpu(processor or "Apple GPU", "apple", None),) if here == "macos-arm64" else ()
    elif sys.platform == "win32":
        processor = platform.processor()
        system = f"Windows {platform.release()} ({platform.version()})"
        gpus = _nvidia() or _windows_adapters()
    else:
        processor, system, gpus = platform.processor(), platform.platform(), _nvidia()
    return Machine(
        platform=here,
        system=system,
        processor=processor or "unknown processor",
        cores=physical_cores() or max(1, (os.cpu_count() or 2) // 2),
        memory_bytes=_memory_bytes(),
        free_bytes=free_space(folder),
        gpus=gpus,
    )


def webview2_version() -> str | None:
    """Version of the Edge WebView2 runtime that draws the window on Windows, if present."""
    if sys.platform != "win32":
        return None
    import winreg

    places = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\EdgeUpdate\Clients"),
    )
    for hive, path in places:
        try:
            with winreg.OpenKey(hive, f"{path}\\{WEBVIEW2_CLIENT}") as key:
                version = str(winreg.QueryValueEx(key, "pv")[0])
        except OSError:
            continue
        if version and version != "0.0.0.0":
            return version
    return None


def visual_cpp_version() -> tuple[int, int] | None:
    """Version of the Microsoft Visual C++ runtime installed for all x64 programs, if any."""
    if sys.platform != "win32":
        return None
    import winreg

    found = []
    for branch in ("SOFTWARE", r"SOFTWARE\WOW6432Node"):
        path = branch + r"\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                if winreg.QueryValueEx(key, "Installed")[0] == 1:
                    found.append(
                        tuple(int(winreg.QueryValueEx(key, n)[0]) for n in ("Major", "Minor"))
                    )
        except (OSError, ValueError):
            continue
    return max(found, default=None)


# ------------------------------------------------------------------ own processes


def _below(root: Path, executable: str | None) -> bool:
    if not executable:
        return False
    try:
        return Path(os.path.realpath(executable)).is_relative_to(os.path.realpath(root))
    except (OSError, ValueError):
        return False


def own_processes(root: Path) -> list:
    """Running programs whose executable is inside ``root``, except this one and its parents."""
    try:
        import psutil
    except ImportError:
        return []
    current = psutil.Process()
    spared = {current.pid, *(parent.pid for parent in current.parents())}
    # The web view of this very window (WebView2) is a child of this process.
    spared |= {child.pid for child in current.children(recursive=True)}
    found = []
    for process in psutil.process_iter(["pid", "name", "exe"]):
        if process.info["pid"] not in spared and _below(root, process.info["exe"]):
            found.append(process)
    return found


def has_living_parent(process) -> bool:
    """False for a program whose starter is gone (adopted by the system or simply absent)."""
    try:
        parent = process.parent()
        return parent is not None and parent.pid > 1
    except Exception:
        return False


def stop_processes(processes: list, timeout: float = 10) -> list:
    """Ask, wait, then force. Returns the processes that are still alive."""
    if not processes:
        return []
    import psutil

    for process in processes:
        try:
            process.terminate()
        except psutil.Error:
            continue
    _gone, alive = psutil.wait_procs(processes, timeout=timeout)
    for process in alive:
        try:
            process.kill()
        except psutil.Error:
            continue
    return psutil.wait_procs(alive, timeout=5)[1]


def private_path(folders: list[Path]) -> str:
    """A search path with the private tools first and only the system's own folders after."""
    entries = [str(folder) for folder in folders]
    if os.name == "nt":
        windows = os.environ.get("SystemRoot", r"C:\Windows")
        entries += [
            windows + r"\System32",
            windows,
            windows + r"\System32\Wbem",
            windows + r"\System32\WindowsPowerShell\v1.0",
            os.environ.get("ProgramFiles", r"C:\Program Files") + r"\NVIDIA Corporation\NVSMI",
        ]
    else:
        entries += ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    return os.pathsep.join(entries)
