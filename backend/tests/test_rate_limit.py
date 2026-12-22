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
    ("env", "headers", "remote_host", "expected"),
    [
        ({}, {"x-forwarded-for": "203.0.113.7", "x-real-ip": "203.0.113.8"}, "10.0.0.1", "10.0.0.1"),
        ({"RENDER": "true"}, {"cf-connecting-ip": "198.51.100.4", "x-forwarded-for": "203.0.113.7"}, "10.0.0.1", "198.51.100.4"),
        ({"RENDER": "true"}, {"x-forwarded-for": "203.0.113.7"}, "10.0.0.1", "10.0.0.1"),
        ({"VERCEL": "1"}, {"x-real-ip": "198.51.100.5", "cf-connecting-ip": "203.0.113.7"}, "10.0.0.1", "198.51.100.5"),
        ({"TRUSTED_IP_HEADER": "Fly-Client-IP"}, {"fly-client-ip": "198.51.100.6"}, "10.0.0.1", "198.51.100.6"),
        ({}, {}, None, "unknown"),
    ],
)
def test_client_key_only_reads_the_header_the_host_guarantees(monkeypatch, env, headers, remote_host, expected):
    for name in ("RENDER", "VERCEL", "TRUSTED_IP_HEADER"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    assert client_key(headers, remote_host) == expected
