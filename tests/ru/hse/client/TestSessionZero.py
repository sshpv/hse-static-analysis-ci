from unittest import mock

from ru.hse.client.AccountManager import AccountManager
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class TestSessionZero:
    """Сервер с пустой БД выдаёт первой сессии номер 0.

    Раньше клиент проверял сессию через истинность (if answer / if not session),
    поэтому сессия 0 считалась отсутствующей.
    """

    def setup_method(self):
        self.data_source = mock.create_autospec(IAccountDataSource)
        self.auth_source = mock.create_autospec(IAuthorizationSource)

    def test_register_with_session_zero(self):
        self.auth_source.register.return_value = OperationResponse(
            OperationResponse.SUCCEED, 0
        )
        manager = AccountManager(self.auth_source, self.data_source)

        account = manager.register("first_user", "somePassword")

        assert account is not None
        assert account.active_session == 0
        assert manager.get_exceptions() == []

    def test_logout_with_session_zero(self):
        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, 0
        )
        self.auth_source.logout.return_value = OperationResponse(
            OperationResponse.SUCCEED, None
        )
        manager = AccountManager(self.auth_source, self.data_source)
        account = manager.login("first_user", "somePassword")

        assert manager.logout(account) is True
        self.auth_source.logout.assert_called_once_with("first_user", 0)
