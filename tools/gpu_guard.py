"""Run a command only while the GPU stays cool. Usage:
    python gpu_guard.py [--start-max 68] [--kill-at 82] [--cool-to 64] -- <command ...>

* waits (up to 15 min) until the GPU is <= --start-max before starting;
* polls every 5 s; at >= --kill-at it kills the whole process tree, unloads
  Ollama models and exits with code 90 (the caller may resume after cooling);
* always unloads Ollama models afterwards so the GPU returns to idle.
"""
import argparse
import os
import subprocess
import sys
import time
import ctypes


def available_gib():
    """Available physical RAM on Windows; failure refuses the run."""
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in (
                "total_phys", "avail_phys", "total_page", "avail_page",
                "total_virtual", "avail_virtual", "avail_extended")]
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Cannot measure available RAM")
    return status.avail_phys / 1024 ** 3


def require_memory(minimum):
    available = available_gib()
    if available < minimum:
        print(f"[guard] Available RAM {available:.2f} GiB < {minimum:.2f} GiB; stopping", flush=True)
        sys.exit(92)
    return available

OLLAMA = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")


def temp():
    out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=15).stdout.strip().splitlines()
    return float(out[0])


def unload():
    try:
        listing = subprocess.run([OLLAMA, "ps"], capture_output=True, text=True, timeout=20).stdout.splitlines()[1:]
        for line in listing:
            if line.strip():
                subprocess.run([OLLAMA, "stop", line.split()[0]], capture_output=True, timeout=30)
    except Exception as exc:  # best effort
        print(f"[guard] unload failed: {exc}", flush=True)


def wait_cool(limit, why, poll_seconds=20):
    deadline = time.time() + 900
    while True:
        t = temp()
        if t <= limit:
            return t
        if time.time() > deadline:
            print(f"[guard] GPU still {t}C after 15 min ({why}); refusing to continue", flush=True)
            sys.exit(91)
        print(f"[guard] GPU {t}C > {limit}C ({why}); cooling...", flush=True)
        time.sleep(poll_seconds)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start-max", type=int, default=58)
    p.add_argument("--kill-at", type=int, default=83)
    p.add_argument("--min-free-gib", type=float, default=2.0)
    p.add_argument("--cool-to", type=int, default=64)
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    a = p.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        sys.exit("no command")
    print(f"[guard] start temp {wait_cool(a.start_max, 'before start')}C", flush=True)
    require_memory(a.min_free_gib)
    proc = subprocess.Popen(cmd)
    peak, last = 0, 0.0
    try:
        while proc.poll() is None:
            time.sleep(5)
            require_memory(a.min_free_gib)
            t = temp()
            peak = max(peak, t)
            if time.time() - last > 60:
                print(f"[guard] GPU {t}C (peak {peak}C)", flush=True)
                last = time.time()
            if t >= a.kill_at:
                print(f"[guard] OVERHEAT {t}C >= {a.kill_at}C: killing run", flush=True)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
                unload()
                wait_cool(a.cool_to, "after overheat")
                sys.exit(90)
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        unload()
    print(f"[guard] finished exit={proc.returncode} peak={peak}C", flush=True)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
