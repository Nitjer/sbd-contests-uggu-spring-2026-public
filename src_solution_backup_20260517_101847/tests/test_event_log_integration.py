from src_solution.abu.other.event_log import EventLevel, default_log
import tempfile
from pathlib import Path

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
