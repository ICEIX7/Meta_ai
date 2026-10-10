import asyncio
import os
import platform
import re
import subprocess
import json
from pathlib import Path

from app.tools.base import Tool


def _run(*command: str) -> str:
    result = subprocess.run(command, capture_output=True, text=True, timeout=8, check=False)
    return result.stdout.strip()


class SystemTool(Tool):
    name = "system"
    capability = "system_metrics"
    description = "Read CPU load, memory, battery, uptime, and thermal state"
    schema = {"type": "object", "required": ["action"], "properties": {"action": {"const": "metrics"}}}

    async def execute(self, arguments: dict):
        if arguments.get("action") != "metrics":
            raise ValueError(f"Unknown system action: {arguments.get('action')}")
        return await asyncio.to_thread(self._metrics)

    def _metrics(self):
        load = os.getloadavg()
        result = {
            "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
            "load_average": {"1m": load[0], "5m": load[1], "15m": load[2]},
            "memory": {},
            "battery": {"available": False},
            "thermal": {"state": "unknown", "temperature_c": None},
        }
        if platform.system() == "Darwin":
            vm = _run("vm_stat")
            page_size_match = re.search(r"page size of (\d+) bytes", vm)
            page_size = int(page_size_match.group(1)) if page_size_match else 4096
            pages = {key: int(value.replace(".", "")) for key, value in re.findall(r"^([^:]+):\s+(\d+\.)$", vm, re.MULTILINE)}
            total = int(_run("sysctl", "-n", "hw.memsize") or 0)
            free = (pages.get("Pages free", 0) + pages.get("Pages inactive", 0)) * page_size
            result["memory"] = {"total_bytes": total, "available_bytes": free, "used_percent": round((1 - free / total) * 100, 1) if total else None}
            power = _run("pmset", "-g", "batt")
            percent = re.search(r"(\d+)%", power)
            result["battery"] = {
                "available": bool(percent),
                "percent": int(percent.group(1)) if percent else None,
                "charging": "AC Power" in power and "discharging" not in power,
            }
            thermal = _run("pmset", "-g", "therm")
            result["thermal"] = {
                "state": "warning" if "warning" in thermal.lower() else "nominal",
                "temperature_c": None,
                "note": "macOS does not expose a stable Celsius sensor API; state is reported without inventing a temperature.",
            }
            for candidate in (Path("/opt/homebrew/bin/macmon"), Path("/usr/local/bin/macmon")):
                if not candidate.exists():
                    continue
                try:
                    process = subprocess.run(
                        [str(candidate), "--interval", "250", "pipe"], capture_output=True,
                        text=True, timeout=3, check=False,
                    )
                    output = process.stdout
                except subprocess.TimeoutExpired as exc:
                    output = exc.stdout.decode() if isinstance(exc.stdout, bytes) else str(exc.stdout or "")
                for line in output.splitlines():
                    try:
                        sample = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    cpu = sample.get("temp", {}).get("cpu_temp_avg")
                    gpu = sample.get("temp", {}).get("gpu_temp_avg")
                    if isinstance(cpu, (int, float)) or isinstance(gpu, (int, float)):
                        result["thermal"].update({"temperature_c": cpu, "cpu_celsius": cpu, "gpu_celsius": gpu, "source": "macmon"})
                        break
                if result["thermal"].get("source"):
                    break
        return result


system_tool = SystemTool()
