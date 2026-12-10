import pytest

from services.rate_limit import RateLimiter, client_key


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_requests_over_the_limit_are_refused_until_the_window_slides():
    clock = FakeClock()
    limiter = RateLimiter(max_requests=2, window_seconds=60, clock=clock)

    assert limiter.hit("1.1.1.1") is None
    clock.now += 10
    assert limiter.hit("1.1.1.1") is None
    clock.now += 5
    assert limiter.hit("1.1.1.1") == pytest.approx(45.0)

    clock.now += 46  # the first request is now outside the 60 s window
    assert limiter.hit("1.1.1.1") is None


def test_clients_are_counted_separately():
    limiter = RateLimiter(max_requests=1, window_seconds=60, clock=FakeClock())

    assert limiter.hit("1.1.1.1") is None
    assert limiter.hit("1.1.1.1") is not None
    assert limiter.hit("2.2.2.2") is None


def test_zero_disables_the_limit():
    limiter = RateLimiter(max_requests=0, clock=FakeClock())

    assert not limiter.enabled
    assert all(limiter.hit("1.1.1.1") is None for _ in range(100))


@pytest.mark.parametrize(
    ("forwarded_for", "remote_host", "expected"),
    [
        ("203.0.113.7, 10.0.0.1", "10.0.0.2", "203.0.113.7"),
        (" 203.0.113.7 ", None, "203.0.113.7"),
        (None, "198.51.100.4", "198.51.100.4"),
        ("", None, "unknown"),
    ],
)
def test_client_key(forwarded_for, remote_host, expected):
    assert client_key(forwarded_for, remote_host) == expected
