import json
import multiprocessing
from pathlib import Path


class SecurityMonitor:
    def __init__(self, policies_path: Path):
        with open(policies_path) as f:
            self.policies = json.load(f)
        self.allowed = self.policies["allows"]

    def check(self, from_domain: str, to_domain: str, msg_type: str) -> bool:
        for rule in self.allowed:
            if rule["from"] == from_domain and rule["to"] == to_domain and rule["type"] == msg_type:
                return True
        return False


def monitor_loop(in_queue: multiprocessing.Queue, out_queue: multiprocessing.Queue):
    policies_path = Path(__file__).parent / "sys" / "ipc_policies.json"
    monitor = SecurityMonitor(policies_path)
    from .mission_controller import MissionController
    controller = MissionController()
    while True:
        msg = in_queue.get()
        from_domain = msg.get("from", "unknown")
        to_domain = msg.get("to", "tcb")
        msg_type = msg.get("type")
        if monitor.check(from_domain, to_domain, msg_type):
            response = controller.handle(msg)
            out_queue.put(response)
        else:
            out_queue.put({"error": "forbidden", "type": msg_type})
