import os
import shutil
import socket
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from random import randint

import pytest
import requests

from ru.hse.client.Client import Client

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 7000


def _wait_port(host: str, port: int, timeout_s: float = 10.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Server did not start on {host}:{port} within {timeout_s}s")


def _wait_routes(base_url: str, timeout_s: float = 10.0) -> None:
    # Javalin открывает порт раньше, чем регистрирует обработчики, и первые
    # запросы получают 404. Ждём, пока /login начнёт отвечать.
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with suppress(requests.RequestException):
            response = requests.post(f"{base_url}/login", json={}, timeout=1)
            if response.status_code != 404:
                return
        time.sleep(0.1)
    raise RuntimeError(f"Server routes at {base_url} are not ready in {timeout_s}s")


def _stop_server(process: subprocess.Popen) -> None:
    with suppress(OSError, ValueError):
        if process.stdin:
            process.stdin.write("stop\n")
            process.stdin.flush()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield "external-server"
            return

        java = shutil.which("java")
        if java is None:
            pytest.fail("java is required to run the local test server")

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"

        # Аргументы фиксированы (полный путь к java и jar из репозитория),
        # shell не используется.
        process = subprocess.Popen(
            [java, "-jar", jar_path.name],
            cwd=str(server_dir),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )

        try:
            _wait_port(SERVER_HOST, SERVER_PORT, timeout_s=20)
            _wait_routes(f"http://{SERVER_HOST}:{SERVER_PORT}", timeout_s=20)
            yield "local-server"
        finally:
            _stop_server(process)

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL", "http://localhost:7000"), None)

    def test_client_register_success(self):
        # arrange
        rand_value = randint(0, 2000)
        login = f"loginRegisterCorrect_{rand_value}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        rand_value = randint(0, 2000)
        login = f"loginCorrectForRelogin_{rand_value}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)
