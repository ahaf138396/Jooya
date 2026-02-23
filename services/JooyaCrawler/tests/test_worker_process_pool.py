from crawler import worker


def test_shutdown_process_pool_before_get_process_pool():
    worker._PROCESS_POOL = None
    worker._PROCESS_POOL_SHUTDOWN = False

    worker.shutdown_process_pool()

    assert worker._PROCESS_POOL is None
    assert worker._PROCESS_POOL_SHUTDOWN is True