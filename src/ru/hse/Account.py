from typing import Callable, Optional

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse

# Коды ошибок, которые операция передаёт наверх как есть (тело отбрасывается)
_WITHDRAW_ERROR_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.INCORRECT_SESSION,
        OperationResponse.NOT_LOGGED,
    }
)
_DEPOSIT_ERROR_CODES = frozenset(
    {
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.NOT_LOGGED,
    }
)
_BALANCE_ERROR_CODES = _WITHDRAW_ERROR_CODES

# Коды, для которых сервер обязан вернуть баланс (float) в теле ответа
_WITHDRAW_VALUE_CODES = frozenset(
    {OperationResponse.SUCCEED, OperationResponse.NO_MONEY}
)
_SUCCEED_ONLY = frozenset({OperationResponse.SUCCEED})

StorageCall = Callable[[IAccountDataSource, int], OperationResponse]


def _process_storage_response(
    response: OperationResponse,
    error_codes: frozenset[int],
    value_codes: frozenset[int],
) -> OperationResponse:
    code = response.code
    if code in error_codes:
        return OperationResponse(code)
    if code == OperationResponse.UNDEFINED_ERROR:
        return response
    if code in value_codes and isinstance(response.body, float):
        return OperationResponse(code, response.body)
    return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)


class Account:
    def __init__(self, login: str):
        self.storage: Optional[IAccountDataSource] = None
        self.login = login
        self.active_session: Optional[int] = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> Optional[int]:
        return self.active_session

    def _call_storage(
        self,
        call: StorageCall,
        error_codes: frozenset[int],
        value_codes: frozenset[int],
    ) -> OperationResponse:
        storage = self.storage
        session = self.active_session
        if storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = call(storage, session)
        return _process_storage_response(response, error_codes, value_codes)

    def withdraw(self, amount: float) -> OperationResponse:
        return self._call_storage(
            lambda storage, session: storage.withdraw(self.login, session, amount),
            _WITHDRAW_ERROR_CODES,
            _WITHDRAW_VALUE_CODES,
        )

    def deposit(self, amount: float) -> OperationResponse:
        return self._call_storage(
            lambda storage, session: storage.deposit(self.login, session, amount),
            _DEPOSIT_ERROR_CODES,
            _SUCCEED_ONLY,
        )

    def get_balance(self) -> OperationResponse:
        return self._call_storage(
            lambda storage, session: storage.get_balance(self.login, session),
            _BALANCE_ERROR_CODES,
            _SUCCEED_ONLY,
        )

    def init_data_storage(self, accounts_data: Optional[IAccountDataSource]) -> None:
        self.storage = accounts_data
