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


def monitor_loop(in_queue, out_queue):
    policies_path = Path(__file__).parent / "sys" / "ipc_policies.json"
    monitor = SecurityMonitor(policies_path)
    from .mission_controller import MissionController
    controller = MissionController()
    while True:
        msg = in_queue.get()
        response = handle_one_message(msg, controller, monitor)
        out_queue.put(response)

def handle_one_message(msg, controller, monitor):
    from_domain = msg.get("from", "unknown")
    to_domain = msg.get("to", "tcb")
    msg_type = msg.get("type")
    if monitor.check(from_domain, to_domain, msg_type):
        return controller.handle(msg)
    else:
        return {"error": "forbidden", "type": msg_type}