from collections import deque
from threading import Lock
from typing import Callable, Optional

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse

# Ответы сервера на register/login, которые сохраняются как есть
_CALL_REGISTER_PASS_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.ALREADY_INITIATED,
    }
)
_CALL_LOGIN_PASS_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.NO_USER_INCORRECT_PASSWORD,
        OperationResponse.ALREADY_LOGGED,
    }
)
_CALL_LOGOUT_PASS_CODES = frozenset(
    {
        OperationResponse.SUCCEED,
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.NOT_LOGGED,
        OperationResponse.INCORRECT_SESSION,
    }
)

# Ошибки, которые регистрируются в журнале исключений без обёртки
_REGISTER_ERROR_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.INCORRECT_RESPONSE,
        OperationResponse.ALREADY_LOGGED,
    }
)
_LOGIN_ERROR_CODES = _REGISTER_ERROR_CODES | {
    OperationResponse.NO_USER_INCORRECT_PASSWORD
}
_LOGOUT_ERROR_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.NOT_LOGGED,
        OperationResponse.INCORRECT_SESSION,
        OperationResponse.INCORRECT_RESPONSE,
    }
)

AuthCall = Callable[[str, str], OperationResponse]


def _incorrect_response(response: OperationResponse) -> OperationResponse:
    return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)


def _already_initiated(_account: Account) -> OperationResponse:
    return OperationResponse(OperationResponse.ALREADY_INITIATED)


def _already_logged(account: Account) -> OperationResponse:
    # Для login в теле ошибки передаётся номер уже активной сессии
    return OperationResponse(OperationResponse.ALREADY_LOGGED, account.active_session)


class AccountManager:
    def __init__(
        self,
        serv: Optional[IAuthorizationSource],
        server_accounts_data: Optional[IAccountDataSource],
    ):
        if serv is None or server_accounts_data is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data: IAuthorizationSource = serv
        self.server_accounts_data: IAccountDataSource = server_accounts_data
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}

    @staticmethod
    def get_encoded_password(password: str) -> str:
        return f"encoded_{password}"

    def register(self, login: str, password: str) -> Optional[Account]:
        return self._authorize(
            login,
            password,
            _already_initiated,
            self.call_register,
            _REGISTER_ERROR_CODES,
        )

    def login(self, login: str, password: str) -> Optional[Account]:
        return self._authorize(
            login,
            password,
            _already_logged,
            self.call_login,
            _LOGIN_ERROR_CODES,
        )

    def _authorize(
        self,
        login: str,
        password: str,
        already_active: Callable[[Account], OperationResponse],
        call: AuthCall,
        error_codes: frozenset[int],
    ) -> Optional[Account]:
        if not login or not password:
            self._register_code(OperationResponse.NULL_ARGUMENT)
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account:
                error = already_active(active_account)
                self.register_exception(OperationException(error))
                return None

            response = call(login, self.get_encoded_password(password))
            account = response.body
            if response.code == OperationResponse.SUCCEED and isinstance(
                account, Account
            ):
                self.active_accounts[login] = account
                return account
            self._register_response_error(response, error_codes)
            return None

    def _create_account(self, login: str, session: int) -> Account:
        account = Account(login)
        account.active_session = session
        account.init_data_storage(self.server_accounts_data)
        return account

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        if response.code == OperationResponse.SUCCEED:
            answer = response.body
            if answer and isinstance(answer, int):
                account = self._create_account(login, answer)
                return OperationResponse(OperationResponse.SUCCEED, account)
            return _incorrect_response(response)
        if response.code in _CALL_REGISTER_PASS_CODES:
            return response
        return _incorrect_response(response)

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.login(login, password)
        if response.code == OperationResponse.SUCCEED:
            answer = response.body
            if isinstance(answer, int):
                account = self._create_account(login, answer)
                return OperationResponse(OperationResponse.SUCCEED, account)
            return _incorrect_response(response)
        if response.code in _CALL_LOGIN_PASS_CODES:
            return response
        return _incorrect_response(response)

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if not session:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in _CALL_LOGOUT_PASS_CODES:
            return response
        return _incorrect_response(response)

    def logout(self, account: Optional[Account]) -> bool:
        if not account or not account.get_login():
            self._register_code(OperationResponse.NULL_ARGUMENT)
            return False
        with self.accounts_lock:
            active_account = self.active_accounts.get(account.get_login())
            if not active_account:
                self._register_code(OperationResponse.NOT_LOGGED)
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                del self.active_accounts[account.get_login()]
                return True
            self._register_response_error(response, _LOGOUT_ERROR_CODES)
            return False

    def _register_code(self, code: int) -> None:
        self.register_exception(OperationException(OperationResponse(code)))

    def _register_response_error(
        self, response: OperationResponse, error_codes: frozenset[int]
    ) -> None:
        if response.code not in error_codes:
            response = _incorrect_response(response)
        self.register_exception(OperationException(response))

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            # Возвращается копия, чтобы вызывающий код не менял журнал
            return list(self.exceptions_list)
