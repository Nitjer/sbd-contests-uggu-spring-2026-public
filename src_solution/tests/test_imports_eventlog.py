from src_solution.abu.other.event_log import default_log, EventLevel

def test_basic_import():
    assert default_log is not None
    assert EventLevel.INFO == "INFO"