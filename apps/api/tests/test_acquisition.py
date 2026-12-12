from datetime import date
from socket import AF_INET, AF_INET6, SOCK_STREAM
from time import monotonic

import pytest

from eiradar.evidence.connectors import (
    MAX_RESPONSE,
    AcquisitionError,
    Window,
    read_response,
    request_for,
    vetted_address,
)


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:8.8.8.8", "ff02::1"]
)
def test_private_and_special_addresses_are_rejected(address, monkeypatch):
    family = AF_INET6 if ":" in address else AF_INET
    monkeypatch.setattr(
        "socket.getaddrinfo",
        lambda *_args, **_kwargs: [
            (family, SOCK_STREAM, 6, "", (address, 443)),
        ],
    )
    with pytest.raises(AcquisitionError, match="destination_rejected"):
        vetted_address("pncp.gov.br")


class Response:
    def __init__(self, status=200, headers=None, content=b"{}"):
        self.status = status
        self.headers = headers or {"Content-Type": "application/json"}
        self.content = content

    def getheader(self, key, default=None):
        return self.headers.get(key, default)

    def read1(self, size):
        chunk, self.content = self.content[:size], self.content[size:]
        return chunk


def test_redirect_rate_limit_and_bounded_stream():
    deadline = monotonic() + 5
    with pytest.raises(AcquisitionError, match="http_302"):
        read_response(Response(302, {"Location": "https://example.com/redirect"}), deadline)
    with pytest.raises(AcquisitionError, match="http_429") as error:
        read_response(Response(429, {"Retry-After": "20"}), deadline)
    assert error.value.retry and error.value.delay == 20
    with pytest.raises(AcquisitionError, match="invalid_media_type"):
        read_response(Response(headers={"Content-Encoding": "gzip"}), deadline)
    with pytest.raises(AcquisitionError, match="response_too_large"):
        read_response(Response(content=b"a" * (MAX_RESPONSE + 1)), deadline)
    with pytest.raises(TimeoutError):
        read_response(Response(), monotonic() - 1)
    path, body = request_for("pncp", Window(date(2026, 2, 1), date(2026, 2, 2)), 2)
    assert "pagina=2" in path and body is None
    with pytest.raises(AcquisitionError, match="invalid_checkpoint"):
        request_for("pncp", Window(date(2026, 2, 1), date(2026, 2, 2)), 21)
