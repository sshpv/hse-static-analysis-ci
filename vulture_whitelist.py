"""Белый список vulture для src.

Каждая запись соответствует коду, который используется, но вызывается
не из src, поэтому vulture его не видит. Обоснование есть в REPORT.md.
"""

from ru.hse.client.ApiClient import ApiClient
from ru.hse.IAuthorizationSource import IAuthorizationSource

# ping(host, retry_count) входит в публичный контракт IAuthorizationSource
# (абстрактный метод) и его реализацию в ApiClient. Внутри src его никто
# не вызывает: это точка входа для внешнего кода, покрыта тестом
# tests/ru/hse/client/TestApiClientPing.py.
IAuthorizationSource.ping
ApiClient.ping
