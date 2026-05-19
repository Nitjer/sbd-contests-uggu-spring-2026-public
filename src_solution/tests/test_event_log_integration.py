from src_solution.abu.other.event_log import EventLevel, default_log


def test_event_log_import():
    default_log.record(EventLevel.INFO, "test")
    assert len(default_log.ring_snapshot()) > 0


def test_event_log_ring():
    log = default_log
    log.record(EventLevel.INFO, "msg1")
    log.record(EventLevel.ERROR, "msg2")
    ring = log.ring_snapshot()
    assert len(ring) >= 2


def test_event_log_full_tail(tmp_path):
    # можно временно подменить каталог логов
    pass

def test_log_clear_ring():
    log = default_log
    # заполним кольцо
    for i in range(10):
        log.record(EventLevel.INFO, f"msg{i}")
    ring = log.ring_snapshot()
    assert len(ring) == 10
    # добавим ещё одно сообщение, самое старое должно вытесниться
    log.record(EventLevel.INFO, "new")
    new_ring = log.ring_snapshot()
    assert len(new_ring) == 10
    assert "msg0" not in new_ring

def test_event_log_ring_wrap():
    from src_solution.abu.other.event_log import default_log, EventLevel
    # Очистим кольцо? Нельзя, но можно заполнить.
    for i in range(15):
        default_log.record(EventLevel.INFO, f"msg{i}")
    ring = default_log.ring_snapshot()
    assert len(ring) == 10  # размер кольца
