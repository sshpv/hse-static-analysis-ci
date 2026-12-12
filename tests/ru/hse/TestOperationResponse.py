import base64
import json

import pytest

from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse

# Ответы реального сервера (server/HomeTask04Java.jar): тело закодировано
# стандартной Java-сериализацией java.lang.Long / java.lang.Double в base64.
SERVER_LONG_57 = (
    "0|2|rO0ABXNyAA5qYXZhLmxhbmcuTG9uZzuL5JDMjyPfAgABSgAFdmFsdWV4cgAQamF2YS5s"
    "YW5nLk51bWJlcoaslR0LlOCLAgAAeHAAAAAAAAAAOQ=="
)
SERVER_DOUBLE_12_5 = (
    "7|2|rO0ABXNyABBqYXZhLmxhbmcuRG91YmxlgLPCSilr+wQCAAFEAAV2YWx1ZXhyABBqYXZh"
    "LmxhbmcuTnVtYmVyhqyVHQuU4IsCAAB4cEApAAAAAAAA"
)


class TestOperationResponse:
    def test_from_string_code_only(self):
        response = OperationResponse.from_string("2")
        assert response.code == OperationResponse.NOT_LOGGED
        assert response.body is None

    def test_from_string_string_body(self):
        response = OperationResponse.from_string("2|1|Username и password обязательны")
        assert response.code == OperationResponse.NOT_LOGGED
        assert response.body == "Username и password обязательны"

    def test_from_string_java_long_body(self):
        response = OperationResponse.from_string(SERVER_LONG_57)
        assert response.code == OperationResponse.SUCCEED
        assert response.body == 57

    def test_from_string_java_double_body(self):
        response = OperationResponse.from_string(SERVER_DOUBLE_12_5)
        assert response.code == OperationResponse.NO_MONEY
        assert isinstance(response.body, float)
        assert response.body == pytest.approx(12.5)

    def test_from_string_nested_body(self):
        response = OperationResponse.from_string("4|3|6|1|bad session")
        assert response.code == OperationResponse.INCORRECT_RESPONSE
        assert isinstance(response.body, OperationResponse)
        assert response.body.code == OperationResponse.INCORRECT_SESSION
        assert response.body.body == "bad session"

    @pytest.mark.parametrize(
        ("raw", "expected_body"),
        [
            ("garbage", "garbage"),
            ("x|1|text", "x|1|text"),
            ("0|9|payload", "9|payload"),
            ("0|2|not-base64-java", "2|not-base64-java"),
            ("-1", "-1"),
        ],
    )
    def test_from_string_invalid_input(self, raw, expected_body):
        response = OperationResponse.from_string(raw)
        assert response.code == OperationResponse.UNDEFINED_ERROR
        assert response.body == expected_body

    def test_to_result_string_round_trip_for_text_and_nested(self):
        original = OperationResponse(
            OperationResponse.INCORRECT_RESPONSE,
            OperationResponse(OperationResponse.INCORRECT_SESSION, "bad session"),
        )
        restored = OperationResponse.from_string(original.to_result_string())
        assert restored.code == original.code
        assert restored.body.code == OperationResponse.INCORRECT_SESSION
        assert restored.body.body == "bad session"

    def test_to_result_string_serializes_value_as_json(self):
        result = OperationResponse(OperationResponse.SUCCEED, 10.5).to_result_string()
        code, mode, payload = result.split("|")
        assert code == "0"
        assert mode == "2"
        assert json.loads(base64.b64decode(payload)) == 10.5

    def test_to_result_string_rejects_unserializable_body(self):
        with pytest.raises(RuntimeError):
            OperationResponse(OperationResponse.SUCCEED, object()).to_result_string()

    def test_str_with_body(self):
        response = OperationResponse(OperationResponse.NO_MONEY, 3.0)
        assert str(response) == "NOT ENOUGH MONEYS ON BALANCE[3.0]"

    def test_operation_exception_delegates_to_response(self):
        exc = OperationException(OperationResponse(OperationResponse.NOT_LOGGED))
        assert str(exc) == "NOT LOGGED"
        assert exc.to_result_string() == "2"
