"""Async bridge to the persistent Mineflayer reconnect runtime."""
import asyncio, json, os, shutil
from dataclasses import dataclass

@dataclass
class Slot:
    number: int
    name: str
    state: str = "offline"
    host: str | None = None
    port: int | None = None
    detail: str = "Not connected"

class MinecraftAdapter:
    def __init__(self, names: dict[str, str]):
        self.slots = {int(k): Slot(int(k), v) for k, v in names.items()}
        self.process = None
        self.lock = asyncio.Lock()
        self.counter = 0

    async def start(self):
        if self.process and self.process.returncode is None: return
        node = shutil.which("node")
        if not node: raise RuntimeError("Node.js 22+ is required.")
        runtime = os.path.join(os.path.dirname(__file__), "mc_runtime.js")
        self.process = await asyncio.create_subprocess_exec(node, runtime, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=None)

    async def _request(self, payload: dict, timeout: float = 20):
        await self.start()
        async with self.lock:
            if not self.process or self.process.returncode is not None: raise RuntimeError("Minecraft runtime is not running")
            self.counter += 1; payload["id"] = self.counter
            self.process.stdin.write((json.dumps(payload) + "\n").encode()); await self.process.stdin.drain()
            try: line = await asyncio.wait_for(self.process.stdout.readline(), timeout=timeout)
            except asyncio.TimeoutError: raise RuntimeError("Minecraft runtime timed out")
            if not line: raise RuntimeError("Minecraft runtime stopped unexpectedly")
            response = json.loads(line.decode())
            if not response.get("ok"): raise RuntimeError(response.get("error", "Minecraft action failed"))
            return response.get("result")

    async def join(self, number: int, host: str, port: int):
        slot=self.slots[number]
        slot.state,slot.host,slot.port="connecting",host,port
        slot.detail="Starting automatic connection/reconnect manager..."
        try:
            result=await self._request({"action":"connect","slot":number,"host":host,"port":port,"username":slot.name})
            slot.detail=result.get("detail","Connection manager started")
        except Exception as exc: slot.state,slot.detail="error",str(exc)[:800]
        return slot

    async def leave(self, number: int):
        slot=self.slots[number]
        try:
            result=await self._request({"action":"disconnect","slot":number})
            slot.state="offline"; slot.detail=result.get("detail","Stopped")
        except Exception as exc: slot.state,slot.detail="error",str(exc)[:800]
        return slot

    async def refresh_status(self):
        try:
            rows=await self._request({"action":"status"})
            for row in rows:
                slot=self.slots[int(row["slot"])]
                slot.state=row.get("state","offline"); slot.host=row.get("host"); slot.port=row.get("port")
                slot.detail=row.get("detail","")
        except Exception as exc:
            for slot in self.slots.values():
                if slot.state != "offline": slot.detail=f"Status unavailable: {exc}"
        return list(self.slots.values())

    async def leave_all(self):
        for number in self.slots: await self.leave(number)

    def status(self): return list(self.slots.values())
