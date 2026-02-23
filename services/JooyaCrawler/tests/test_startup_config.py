import pytest
import signal

from crawler import main


def test_invalid_max_saved_html_bytes_falls_back_without_crash(monkeypatch):
    warnings: list[str] = []

    monkeypatch.setattr(main.logger, "warning", warnings.append)

    parsed = main.parse_max_saved_html_bytes("not-a-number")

    assert parsed == 500_000
    assert warnings == [
        "Ignoring invalid MAX_SAVED_HTML_BYTES value 'not-a-number'; falling back to default 500000 bytes."
    ]

def test_validate_worker_pool_ratio_warns_when_ratio_high(monkeypatch):
    warnings: list[str] = []

    monkeypatch.setattr(main.logger, "warning", lambda message, *args: warnings.append(message.format(*args)))

    main.validate_worker_pool_ratio(worker_count=9, pool_max_size=4, warning_ratio=2.0, error_ratio=3.0)

    assert warnings == [
        "High worker-to-queue-pool ratio detected: WORKERS (9) is 2.25x of QUEUE_POOL_MAX_SIZE (4)."
    ]


def test_validate_worker_pool_ratio_raises_when_ratio_too_high():
    with pytest.raises(SystemExit) as exc_info:
        main.validate_worker_pool_ratio(worker_count=10, pool_max_size=3, warning_ratio=2.0, error_ratio=3.0)

    assert exc_info.value.code == 1


def test_configure_signal_handlers_falls_back_when_loop_not_supported(monkeypatch):
    class UnsupportedLoop:
        def add_signal_handler(self, _sig, _handler):
            raise NotImplementedError

    class DummyEvent:
        def __init__(self):
            self.was_set = False

        def set(self):
            self.was_set = True

    warnings: list[str] = []
    registered: list[tuple[signal.Signals, object]] = []

    monkeypatch.setattr(main.logger, "warning", warnings.append)
    monkeypatch.setattr(
        signal,
        "signal",
        lambda sig, handler: registered.append((sig, handler)),
    )

    shutdown_event = DummyEvent()
    main.configure_signal_handlers(loop=UnsupportedLoop(), shutdown_event=shutdown_event)

    assert warnings == [
        "Async signal handling is limited on this platform; using sync signal fallback."
    ]
    assert [sig for sig, _ in registered] == [signal.SIGINT]

    handler = registered[0][1]
    handler(signal.SIGINT, None)
    assert shutdown_event.was_set is True
