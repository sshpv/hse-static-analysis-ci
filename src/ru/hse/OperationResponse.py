import base64
import json
from io import BytesIO
from typing import Any, Callable, ClassVar

from javaobj import load


class OperationResponse:
    # Константы кодов
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    # Режимы кодирования тела ответа в строковом протоколе сервера
    MODE_STRING = 1
    MODE_SERIALIZED = 2
    MODE_NESTED = 3

    # Предопределённые экземпляры (заполняются после определения класса)
    NOT_LOGGED_RESPONSE: ClassVar["OperationResponse"]
    CONNECTION_ERROR_RESPONSE: ClassVar["OperationResponse"]

    def __init__(self, code: int, body: Any = None):
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        sb = str(self.code)
        if self.body is not None:
            if isinstance(self.body, OperationResponse):
                sb += f"|{self.MODE_NESTED}|" + self.body.to_result_string()
            elif isinstance(self.body, str):
                sb += f"|{self.MODE_STRING}|" + self.body
            else:
                sb += f"|{self.MODE_SERIALIZED}|"
                sb += self._response_to_string(self.body)
        return sb

    @classmethod
    def from_string(cls, string: str) -> "OperationResponse":
        ind = string.find("|")
        body = string
        try:
            if ind > -1:
                code = int(string[:ind])
                body_start = ind + 1
                body = string[body_start:]
                return cls._from_coded_parts(code, body)
            code = int(string)
            if code >= 0:
                return OperationResponse(code, None)
        except (ValueError, RuntimeError):
            pass

        return OperationResponse(cls.UNDEFINED_ERROR, body)

    @classmethod
    def _from_coded_parts(cls, code: int, rest: str) -> "OperationResponse":
        ind = rest.find("|")
        mode = int(rest[:ind])
        decoders: dict[int, Callable[[str], Any]] = {
            cls.MODE_STRING: str,
            cls.MODE_SERIALIZED: cls._response_from_string,
            cls.MODE_NESTED: cls.from_string,
        }
        decoder = decoders.get(mode)
        if decoder is None:
            raise ValueError(f"Unknown body encoding mode: {mode}")
        payload_start = ind + 1
        return OperationResponse(code, decoder(rest[payload_start:]))

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONCE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        sb = self.code_to_error_message(self.code)
        if self.body is not None:
            sb += f"[{str(self.body)}]"
        return sb

    @staticmethod
    def _response_to_string(obj: Any) -> str:
        try:
            serialized = json.dumps(obj).encode("utf-8")
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"Serialization error: {e}") from e
        return base64.b64encode(serialized).decode("utf-8")

    @staticmethod
    def _response_from_string(string: str) -> Any:
        try:
            data = base64.b64decode(string)
            java_obj = load(BytesIO(data))
            return java_obj.value
        except Exception as e:
            raise RuntimeError(f"Deserialization error: {e}") from e


# Инициализация статических экземпляров после определения класса
OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(
    OperationResponse.NOT_LOGGED, None
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR, None
)
