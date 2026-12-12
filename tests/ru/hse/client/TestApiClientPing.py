import socket

from ru.hse.client.ApiClient import ApiClient


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class TestApiClientPing:
    def test_ping_reachable_host(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.bind(("127.0.0.1", 0))
            server.listen(1)
            port = server.getsockname()[1]
            client = ApiClient(f"http://127.0.0.1:{port}")

            assert client.ping("127.0.0.1", 1) is True

    def test_ping_unreachable_port(self):
        client = ApiClient(f"http://127.0.0.1:{_free_port()}")

        assert client.ping("127.0.0.1", 2) is False

    def test_ping_host_is_not_passed_to_shell(self):
        # Раньше host подставлялся в команду shell ("ping -c 1 {host}").
        # Теперь это просто имя хоста: такая строка не резолвится -> False.
        client = ApiClient("http://127.0.0.1:1")

        assert client.ping("127.0.0.1; echo injected", 1) is False
