import socket
from typing import Any
from urllib.parse import urlparse

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse

# Таймаут HTTP-запроса к серверу: (подключение, чтение), секунды
REQUEST_TIMEOUT = (5, 30)
# Таймаут одной попытки проверки доступности сервера, секунды
PING_TIMEOUT = 3
DEFAULT_PORTS = {"http": 80, "https": 443}
JSON_HEADERS = {"Content-Type": "application/json"}


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str):
        self.connection_uri = url

    def _post(self, path: str, payload: dict[str, Any]) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}{path}",
                json=payload,
                headers=JSON_HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as ce:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(ce))
        except requests.RequestException as e:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(e))

    def withdraw(self, login: str, session: int, amount: float) -> OperationResponse:
        payload = {"login": login, "session": session, "amount": amount}
        return self._post("/account/withdraw", payload)

    def deposit(self, login: str, session: int, amount: float) -> OperationResponse:
        payload = {"login": login, "session": session, "amount": amount}
        return self._post("/account/deposit", payload)

    def get_balance(self, login: str, session: int) -> OperationResponse:
        payload = {"login": login, "session": session}
        return self._post("/account/balance", payload)

    def register(self, login: str, password: str) -> OperationResponse:
        payload = {"login": login, "password": password}
        return self._post("/register", payload)

    def login(self, login: str, password: str) -> OperationResponse:
        payload = {"login": login, "password": password}
        return self._post("/login", payload)

    def logout(self, login: str, active_session: int) -> OperationResponse:
        payload = {"login": login, "session": active_session}
        return self._post("/account/logout", payload)

    def _server_port(self) -> int:
        parsed = urlparse(self.connection_uri)
        return parsed.port or DEFAULT_PORTS.get(parsed.scheme, 80)

    def ping(self, host: str, retry_count: int) -> bool:
        """Проверяет, принимает ли host подключения на порту API-сервера.

        Делается до retry_count попыток (минимум одна) TCP-подключения.
        """
        port = self._server_port()
        for _ in range(max(retry_count, 1)):
            try:
                with socket.create_connection((host, port), timeout=PING_TIMEOUT):
                    return True
            except OSError:
                continue
        return False
