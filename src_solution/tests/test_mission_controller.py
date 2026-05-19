from src_solution.abu.tcb.mission_controller import MissionController


def test_enforce_depth_cap():
    ctrl = MissionController()
    assert ctrl._enforce_depth_cap(10, 20) is True
    assert ctrl._enforce_depth_cap(20, 20) is True
    assert ctrl._enforce_depth_cap(21, 20) is False


def test_enforce_rpm_cap():
    ctrl = MissionController()
    assert ctrl._enforce_rpm_cap(100, 200) is True
    assert ctrl._enforce_rpm_cap(200, 200) is True
    assert ctrl._enforce_rpm_cap(201, 200) is False


def test_should_emergency_stop():
    ctrl = MissionController()
    assert ctrl._should_emergency_stop("high", []) is True
    assert ctrl._should_emergency_stop(
        "medium", [0.95, 0.96], threshold=0.9) is True
    assert ctrl._should_emergency_stop(
        "low", [0.1, 0.1], threshold=0.9) is False


def test_handle_start_mission():
    ctrl = MissionController()
    resp = ctrl.handle(
        {"type": "start_mission", "target_depth_m": 100, "max_rpm": 250})
    assert resp["status"] == "accepted"
    assert ctrl.mission_active is True
    assert ctrl.target_depth == 100


def test_handle_tick_emergency():
    ctrl = MissionController()
    ctrl.handle({"type": "start_mission",
                "target_depth_m": 100, "max_rpm": 300})
    # Имитируем высокий риск через вибрацию
    resp = ctrl.handle(
        {"type": "tick", "vibration_samples": [0.95, 0.96, 0.97]})
    assert resp.get("stopped") == "emergency"
    assert ctrl.mission_active is False


def test_tick_exceeds_depth():
    ctrl = MissionController()
    ctrl.handle({"type": "start_mission", "target_depth_m": 5, "max_rpm": 300})
    # Делаем 10 тиков – глубина 5.0 (ровно цель). Миссия должна стать
    # completed.
    for _ in range(10):
        resp = ctrl.handle({"type": "tick",
                            "suggested_rpm": 100,
                            "env_max_rpm": 300,
                            "vibration_samples": []})
    # 11-й тик – глубина 5.5 > 5.0 – ожидаем depth_cap
    resp = ctrl.handle({"type": "tick",
                        "suggested_rpm": 100,
                        "env_max_rpm": 300,
                        "vibration_samples": []})
    assert resp.get("stopped") == "depth_cap"


def test_tick_exceeds_rpm():
    ctrl = MissionController()
    ctrl.handle({"type": "start_mission",
                "target_depth_m": 100, "max_rpm": 100})
    resp = ctrl.handle({"type": "tick",
                        "suggested_rpm": 200,
                        "env_max_rpm": 300,
                        "vibration_samples": []})
    # Миссия не останавливается, а обороты ограничены до max_rpm
    assert resp.get("stopped") is None
    assert resp["rpm"] == 100   # должно быть ограничено
    assert resp["running"] is True


def test_tick_emergency_stop():
    ctrl = MissionController()
    ctrl.handle({"type": "start_mission",
                "target_depth_m": 100, "max_rpm": 300})
    resp = ctrl.handle({"type": "tick", "suggested_rpm": 100,
                       "env_max_rpm": 300, "vibration_samples": [0.95, 0.96]})
    assert resp.get("stopped") == "emergency"

def test_tick_risk_high_causes_emergency():
    ctrl = MissionController()
    ctrl.handle({"type": "start_mission", "target_depth_m": 100, "max_rpm": 300})
    # vibration_samples = [] – risk_flag вернёт low, но можно поднять риск через pressure
    # В вашем контроллере risk вычисляется через риск флаг. Для high risk нужны значения.
    # Проще добавить тест на случай, когда anomaly_vibration возвращает >threshold
    resp = ctrl.handle({
        "type": "tick",
        "suggested_rpm": 100,
        "env_max_rpm": 300,
        "vibration_samples": [0.95, 0.96, 0.97],  # высокая аномалия
        "pressure": 200,
        "torque_nm": 5000
    })
    assert resp.get("stopped") == "emergency"

def test_get_status_when_no_mission():
    ctrl = MissionController()
    resp = ctrl.handle({"type": "get_status"})
    assert resp.get("error") == "no_mission"
    