from typing import Optional, Union

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient

# Ошибки, которые клиент пробрасывает пользователю как исключения.
# Остальные зарегистрированные ошибки только печатаются.
_REGISTER_RAISE_CODES = frozenset(
    {
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.ALREADY_INITIATED,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.CONNECTION_ERROR,
    }
)
_LOGIN_RAISE_CODES = frozenset(
    {
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.ALREADY_LOGGED,
        OperationResponse.NO_USER_INCORRECT_PASSWORD,
    }
)
_LOGOUT_RAISE_CODES = frozenset(
    {
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.NOT_LOGGED,
        OperationResponse.INCORRECT_SESSION,
        OperationResponse.CONNECTION_ERROR,
    }
)


class Client:
    def __init__(
        self,
        auth_source: Union[str, IAuthorizationSource, None],
        data_source: Optional[IAccountDataSource],
    ):
        if isinstance(auth_source, str):
            if data_source is not None:
                raise TypeError("data_source must be None when a server URL is given")
            base_api_client = ApiClient(auth_source)
            self.account_manager = AccountManager(base_api_client, base_api_client)
        else:
            self.account_manager = AccountManager(auth_source, data_source)

    def _raise_new_exceptions(self, since: int, raise_codes: frozenset[int]) -> None:
        for oe in self.account_manager.get_exceptions()[since:]:
            if oe.response.code in raise_codes:
                raise oe
            print(oe)

    def register(self, login: str, password: str) -> Optional[Account]:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.register(login, password)
        if account is None:
            self._raise_new_exceptions(size, _REGISTER_RAISE_CODES)
        return account

    def login(self, login: str, password: str) -> Optional[Account]:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.login(login, password)
        if account is None:
            self._raise_new_exceptions(size, _LOGIN_RAISE_CODES)
        return account

    def logout(self, account: Optional[Account]) -> bool:
        size = len(self.account_manager.get_exceptions())
        result = self.account_manager.logout(account)
        if not result:
            self._raise_new_exceptions(size, _LOGOUT_RAISE_CODES)
        return result

    @staticmethod
    def _unwrap_value(response: OperationResponse) -> float:
        if response.code == OperationResponse.SUCCEED:
            return response.body
        if response.code != OperationResponse.INCORRECT_RESPONSE:
            raise OperationException(response)
        print(response)
        return float("nan")

    @staticmethod
    def get_balance(account: Account) -> float:
        return Client._unwrap_value(account.get_balance())

    @staticmethod
    def withdraw(account: Account, amount: float) -> float:
        return Client._unwrap_value(account.withdraw(amount))

    @staticmethod
    def deposit(account: Account, amount: float) -> float:
        return Client._unwrap_value(account.deposit(amount))
