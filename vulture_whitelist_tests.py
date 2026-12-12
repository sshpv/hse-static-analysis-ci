"""Белый список vulture для tests/ (ложные срабатывания).

Используется только при анализе tests/: vulture tests vulture_whitelist_tests.py
Разбор каждого пункта есть в REPORT.md.
"""

from unittest import mock

# Атрибуты моков. Тест записывает return_value / side_effect, а читает их
# сам unittest.mock при вызове метода мока. vulture видит только запись,
# поэтому считает атрибут неиспользуемым (83 срабатывания).
mock.NonCallableMock.return_value
mock.NonCallableMock.side_effect

# Фикстура pytest с autouse=True: pytest вызывает её сам, по имени её
# никто не упоминает.
server_for_tests
