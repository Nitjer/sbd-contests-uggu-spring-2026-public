import multiprocessing
import threading
import time
import pytest
from pathlib import Path
from src_solution.abu.tcb.security_monitor import SecurityMonitor, monitor_loop


@pytest.mark.security
def test_ipc_allow_rule():
    req_q = multiprocessing.Queue()
    resp_q = multiprocessing.Queue()
    proc = multiprocessing.Process(target=monitor_loop, args=(req_q, resp_q))
    proc.start()

    # Разрешённое сообщение (из политики)
    req_q.put({"from": "other",
               "to": "tcb",
               "type": "start_mission",
               "target_depth_m": 50})
    resp = resp_q.get()
    assert resp.get("status") == "accepted"

    proc.terminate()
    proc.join()


@pytest.mark.security
def test_ipc_deny_rule():
    req_q = multiprocessing.Queue()
    resp_q = multiprocessing.Queue()
    proc = multiprocessing.Process(target=monitor_loop, args=(req_q, resp_q))
    proc.start()

    # Запрещённое сообщение (нет в политике)
    req_q.put({"from": "other", "to": "tcb", "type": "delete_mission"})
    resp = resp_q.get()
    assert "error" in resp and "forbidden" in resp["error"]

    proc.terminate()
    proc.join()


@pytest.mark.security
def test_check_method():
    policies_path = Path("src_solution/abu/tcb/sys/ipc_policies.json")
    monitor = SecurityMonitor(policies_path)
    assert monitor.check("other", "tcb", "start_mission") is True
    assert monitor.check("other", "tcb", "unknown") is False


@pytest.mark.security
def test_monitor_loop_allows():
    req_q = multiprocessing.Queue()
    resp_q = multiprocessing.Queue()
    proc = multiprocessing.Process(target=monitor_loop, args=(req_q, resp_q))
    proc.start()
    req_q.put({"from": "other",
               "to": "tcb",
               "type": "start_mission",
               "target_depth_m": 100})
    resp = resp_q.get()
    assert resp.get("status") == "accepted"
    proc.terminate()
    proc.join()


@pytest.mark.security
def test_monitor_loop_denies():
    req_q = multiprocessing.Queue()
    resp_q = multiprocessing.Queue()
    proc = multiprocessing.Process(target=monitor_loop, args=(req_q, resp_q))
    proc.start()
    req_q.put({"from": "other", "to": "tcb", "type": "invalid"})
    resp = resp_q.get()
    assert resp.get("error") == "forbidden"
    proc.terminate()
    proc.join()

def handle_one_message(msg, controller, monitor):
    from_domain = msg.get("from", "unknown")
    to_domain = msg.get("to", "tcb")
    msg_type = msg.get("type")
    if monitor.check(from_domain, to_domain, msg_type):
        return controller.handle(msg)
    else:
        return {"error": "forbidden", "type": msg_type}
    
def test_monitor_loop_in_thread():
    req_q = multiprocessing.Queue()
    resp_q = multiprocessing.Queue()
    stop_event = threading.Event()

    def target():
        from src_solution.abu.tcb.security_monitor import monitor_loop
        # Запускаем монитор, но он бесконечный. Остановим через stop_event?
        # Проще запустить в демон-потоке и дать ему время на обработку одного сообщения.
        monitor_loop(req_q, resp_q)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    time.sleep(0.1)  # даём монитору запуститься
    req_q.put({"from": "other", "to": "tcb", "type": "start_mission", "target_depth_m": 100})
    resp = resp_q.get(timeout=2)
    assert resp.get("status") == "accepted"