# ДЗ 6. Статический анализ и CI. Аналитическая часть отчёта

Студент: Пухова Александра, БПИ-245.

Фактическая часть (вывод всех анализаторов) формируется автоматически при каждом запуске GitHub Actions: workflow `.github/workflows/static-analysis.yml` собирает файл `reports/static-analysis-report.md`, публикует его в Job Summary запуска и загружает как artifact `static-analysis-report`. Здесь разобраны найденные ошибки, показан вывод до и после исправлений и объяснено каждое изменение кода и конфигурации.

Полные логи всех запусков лежат в репозитории:

| Каталог | Что внутри |
|---|---|
| `docs/logs/1_before/` | исходный код из архива, без изменений |
| `docs/logs/2_after_syntax_fix/` | исправлена только ошибка отступа в `AccountManager.py` (см. раздел 2) |
| `docs/logs/3_after/` | итоговое состояние, те же команды, что в CI |

Первый коммит репозитория содержит код в том виде, в каком он был в архиве, поэтому любое исправление можно посмотреть через `git diff` относительно него.

## Содержание

1. Цепочка проверок в GitHub Actions
2. Исходное состояние
3. black
4. flake8
5. flake8-cognitive-complexity
6. pyrefly
7. vulture (src)
8. bandit (src)
9. pytest
10. Анализ tests/ инструментами vulture и bandit
11. Изменения конфигурации и все исключения
12. Где поведение кода изменилось
13. Итог и локальный запуск

## 1. Цепочка проверок в GitHub Actions

Workflow запускается на `push` и `pull_request`. Он ставит Python 3.13 и Java 17 (Java нужна системным тестам, которые поднимают `server/HomeTask04Java.jar`), устанавливает зависимости из `requirements.txt` и анализаторы из `requirements-dev.txt` (версии зафиксированы), а затем выполняет шаги строго по порядку:

| № | Шаг | Команда |
|---|---|---|
| 1 | black | `python -m black --check --diff src tests ci vulture_whitelist.py vulture_whitelist_tests.py` |
| 2 | flake8 | `python -m flake8 src --extend-ignore=CCR001` |
| 3 | когнитивная сложность | `python -m flake8 src --select=CCR001 --max-cognitive-complexity=7` |
| 4 | pyrefly | `pyrefly check --config pyrefly.toml` |
| 5 | vulture | `python -m vulture src vulture_whitelist.py` |
| 6 | bandit | `python -m bandit -r src` |
| доп. | vulture по tests | `python -m vulture tests vulture_whitelist_tests.py` |
| доп. | bandit по tests | `python -m bandit -r tests -c bandit-tests.yaml` |
| 7 | pytest | `python -m pytest -v` |

Каждый шаг вызывается через `ci/run_check.sh`. Скрипт печатает вывод в лог GitHub, сохраняет его в `reports/logs/<шаг>.log`, записывает код возврата в `reports/status.tsv` и завершается с тем же кодом, что и анализатор. Код берётся из `PIPESTATUS[0]`, то есть `tee` его не подменяет. Если шаг падает, GitHub останавливает job, и следующие шаги не выполняются.

В workflow нет `|| true` и `continue-on-error`. Условие `if: always()` стоит только у трёх служебных шагов в конце: сборка отчёта (`ci/build_report.py`), публикация в Job Summary и загрузка artifact. Они нужны, чтобы отчёт был и у упавшего запуска. Статус job они не меняют: если упал, например, flake8, запуск всё равно будет красным, а в отчёте flake8 будет отмечен как FAIL, а остальные шаги как «не запускался». Это поведение я проверила локально, специально испортив форматирование одного файла.

Отчёт содержит: дату, коммит, ссылку на запуск, сводную таблицу (шаг, статус, код возврата, время), версии инструментов и полный консольный вывод каждой проверки.

## 2. Исходное состояние

Запуск всех инструментов на коде из архива (`docs/logs/1_before/`):

| Инструмент | Результат | Код |
|---|---|---|
| black | 12 файлов нужно переформатировать, 1 файл не разбирается (`AccountManager.py`) | 123 |
| flake8 | 56 замечаний, среди них E999 IndentationError | 1 |
| CCR001 | 4 функции выше порога; `AccountManager.py` не проверен из-за синтаксической ошибки | 1 |
| pyrefly | 39 ошибок, часть из них parse-error | 1 |
| vulture | 39 находок + ошибка разбора `AccountManager.py` | 3 |
| bandit | 12 проблем (High 3, Medium 6, Low 3), `AccountManager.py` пропущен | 1 |
| pytest | 4 ошибки на этапе сбора, ни один тест не запустился | 2 |

Корень почти всех ошибок был один: в `AccountManager.py` строка `def call_register` стояла без отступа. Python считал её функцией модуля, а следующие методы класса получали неверный отступ (IndentationError). Из-за этого файл не импортировался, а анализаторы его либо пропускали, либо выдавали каскад ложных ошибок вида «у AccountManager нет атрибута register_exception».

Поэтому сначала я исправила только этот отступ и перезапустила всё (`docs/logs/2_after_syntax_fix/`). Только после этого стали видны настоящие ошибки в `AccountManager.py`:

| Инструмент | После исправления отступа |
|---|---|
| flake8 | 84 замечания |
| CCR001 | те же 4 функции (в AccountManager сложность методов от 4 до 5) |
| pyrefly | 18 ошибок |
| vulture | 34 находки |
| bandit | 16 проблем (High 3, Medium 6, Low 7) |
| pytest | 60 failed, 11 passed |

Разбор ниже идёт по второму запуску, потому что он полный.

## 3. black

До:

```text
would reformat src/ru/hse/Account.py
error: cannot format src/ru/hse/client/AccountManager.py: cannot use --safe with this file;
failed to parse source file AST: unindent does not match any outer indentation level (<unknown>, line 117)
...
Oh no! 💥 💔 💥
12 files would be reformatted, 3 files would be left unchanged, 1 file would fail to reformat.
```

Причины: в файлах не было перевода строки в конце, строки длиннее 88 символов, одинарные кавычки, лишние пустые строки, пробелы в пустой строке, многострочные `case` с обратным слэшем. Плюс синтаксическая ошибка, из-за которой black отказался форматировать `AccountManager.py`.

Что сделано: исправлен отступ, затем `black src tests` применён ко всему коду. Новый код писался сразу в стиле black. В `pyproject.toml` явно записаны `line-length = 88` (значение по умолчанию, указано явно, чтобы flake8 и black ссылались на одно число) и `target-version = ["py313"]`. Black проверяет не только `src`, но и `tests`, `ci` и оба файла белых списков, чтобы весь Python-код в репозитории был в одном стиле.

После:

```text
All done! ✨ 🍰 ✨
22 files would be left unchanged.
```

## 4. flake8

До (84 замечания после исправления отступа):

| Код | Кол-во | Что это |
|---|---|---|
| E501 | 58 | строка длиннее 79 символов |
| F401 | 11 | неиспользуемый импорт (`string`, `Optional`, `Union`, `javaobj`, `JavaInt`, `atexit`, `threading`, `collections`, `Dict`, `closing`, `urlencode`) |
| W292 | 7 | нет перевода строки в конце файла |
| F821 | 2 | неопределённое имя: `random` в `Account.py:15`, `timeout` в `ApiClient.py:31` |
| F811 | 1 | `Lock` импортирован дважды в `AccountManager.py` |
| E225, E203, E303, E305, W293 | по 1 | пробелы и пустые строки |

Исправления:

- F401, F811: лишние импорты удалены. Дубли `from threading import Lock` и `from collections import deque` сведены в один импорт.
- F821 `random`: в `Account.__init__` вызывался `random.Random(...)` без импорта, из-за этого падало 58 тестов. Сам код генерировал `_private_key`, который нигде не читается, поэтому он удалён (подробно в разделе 7 и 8).
- F821 `timeout`: в `ApiClient.withdraw` был блок `if timeout == -999: time.sleep("5")`. Переменная `timeout` нигде не определена, а `time.sleep` получал строку. Этот блок на любом запросе бросал бы `NameError`, который глушился в `except Exception`, и `withdraw` всегда возвращал бы UNDEFINED_ERROR. Блок удалён.
- E501: часть строк исправил black, остальные переписаны вручную. Порог длины строки поднят до 88 через `.flake8` (обоснование в разделе 11).
- E203: в `OperationResponse.from_string` был срез `string[ind + 1 :]`. Black ставит пробел перед двоеточием в сложных срезах, а flake8 на это ругается. Вместо отключения E203 индекс вынесен в переменную (`body_start = ind + 1; string[body_start:]`), тогда black пробел не ставит и конфликта нет.
- W292, W293, E225, E303, E305: исправлены black.

Отдельно о запуске: в задании flake8 вызывается с `--extend-ignore=CCR001`. Этот ключ в командной строке заменяет `extend-ignore` из `.flake8`, поэтому в `.flake8` нет списка игнорируемых правил, только `max-line-length`.

После:

```text
$ python -m flake8 src --extend-ignore=CCR001
(пустой вывод, код 0)
```

## 5. flake8-cognitive-complexity

До:

```text
src/ru/hse/Account.py:25:5: CCR001 Cognitive complexity is too high (11 > 7)
src/ru/hse/Account.py:49:5: CCR001 Cognitive complexity is too high (8 > 7)
src/ru/hse/Account.py:69:5: CCR001 Cognitive complexity is too high (9 > 7)
src/ru/hse/OperationResponse.py:56:5: CCR001 Cognitive complexity is too high (8 > 7)
```

Это `Account.withdraw` (11), `Account.deposit` (8), `Account.get_balance` (9) и `OperationResponse.from_string` (8). Методы `Client.register/login/logout` имели сложность ровно 7, то есть на пороге. Порог не превышен, но код в них дублировался, поэтому я их тоже переписала.

### Account.withdraw / deposit / get_balance

Все три метода устроены одинаково: проверить, что есть хранилище и сессия, вызвать метод хранилища, затем длинной цепочкой `if/elif` разобрать код ответа. Отличаются они только набором кодов. Например, `withdraw` пропускает INCORRECT_SESSION и NO_MONEY, а `deposit` нет. Сложность набиралась из вложенных `if isinstance(response.body, float)` внутри `elif`.

Что сделано:

- Наборы кодов вынесены в константы `frozenset`: какие ошибки передаются наверх без тела (`_WITHDRAW_ERROR_CODES` и т. д.) и для каких кодов в теле обязан прийти баланс типа float (`_WITHDRAW_VALUE_CODES`, `_SUCCEED_ONLY`).
- Разбор ответа вынесен в функцию `_process_storage_response(response, error_codes, value_codes)`: 4 простые проверки подряд, без вложенности.
- Проверки хранилища и сессии вынесены в `_call_storage`, сам вызов хранилища передаётся лямбдой.
- Каждый из трёх публичных методов теперь состоит из одного вызова.

Таблицы кодов повторяют исходное поведение каждого метода один в один, включая различия между `withdraw` и `deposit`. Это проверяют 22 теста из `TestServerlessAccountModuleData.py`.

Сложность после: `_process_storage_response` 4, `_call_storage` 2, `withdraw/deposit/get_balance` 0.

### OperationResponse.from_string

Было: `if ind > -1` с вложенной цепочкой `if mode == 1 / elif mode == 2 / elif mode == 3 / elif False: return 42` внутри `try`.

Стало: разбор кода оставлен в `from_string`, а выбор декодера тела по режиму перенесён в `_from_coded_parts`, где режимы описаны словарём `{1: str, 2: _response_from_string, 3: from_string}`. Неизвестный режим даёт `ValueError` и, как и раньше, превращается в UNDEFINED_ERROR. Ветка `elif False: return 42` никогда не выполнялась и удалена. Номера режимов вынесены в константы `MODE_STRING`, `MODE_SERIALIZED`, `MODE_NESTED`, они же используются в `to_result_string`.

Сложность после: `from_string` 3, `_from_coded_parts` 1.

### Client и AccountManager

- `Client.register/login/logout`: одинаковый цикл «пройти по новым исключениям, нужные бросить, остальные напечатать» вынесен в `_raise_new_exceptions`. Одинаковая обработка ответа в `get_balance/withdraw/deposit` вынесена в `_unwrap_value`.
- `AccountManager.register/login` почти совпадали. Общая часть вынесена в `_authorize`, различия передаются параметрами. `match` с перечислением кодов через `|` заменён проверкой `code in frozenset(...)`.

После:

```text
$ python -m flake8 src --select=CCR001 --max-cognitive-complexity=7
(пустой вывод, код 0)
```

Максимальная сложность после рефакторинга равна 5 (`AccountManager._authorize`, `AccountManager.call_register`, `OperationResponse.to_result_string`). Полный список значений можно получить, запустив ту же команду с `--max-cognitive-complexity=0`.

## 6. pyrefly

`pyrefly.toml` взят из архива без изменений. До исправлений было 18 ошибок:

| Где | Ошибка | Причина и исправление |
|---|---|---|
| `Account.py:15` | unknown-name `random` | нет импорта; код удалён вместе с `_private_key` (раздел 7) |
| `Account.py:17` | unsupported-operation: set item in `list[None]` | список создавался как `[None] * 256`, затем в него писались строки; ушло вместе с `_private_key` |
| `OperationResponse.py:103` | not-callable: `str` | в `__str__` было `return sb()`, то есть вызов строки. Это реальный баг: любой `print(response)` с телом падал с TypeError. Исправлено на `return sb` |
| `OperationResponse.py:114` | bad-function-definition | `helper_function()` без `self` внутри класса, недостижимый `print` после `return`. Мёртвый код, удалён |
| `AccountManager.py:52, 80` | bad-argument-type: `str \| None` в `password: str` | `get_encoded_password` был объявлен как `-> Optional[str]`. Пустой пароль до вызова уже отсеян проверкой `if not login or not password`, поэтому сигнатура сужена до `(password: str) -> str` |
| `AccountManager.py:65, 94` | bad-argument-count | `OperationException(OperationResponse.INCORRECT_RESPONSE, response)`: два аргумента вместо одного. В рантайме это TypeError на любом неожиданном коде сервера. Исправлено на `OperationException(OperationResponse(INCORRECT_RESPONSE, response))` через функцию `_incorrect_response` |
| `AccountManager.py:142` | bad-argument-type: `Unknown \| None` в `active_session: int` | сессия аккаунта может быть None. Значение сначала сохраняется в локальную переменную, проверяется `if session is None`, после этого тип сужается до `int` (сравнение с None, а не истинность, важно для сессии 0, см. раздел 9) |
| `AccountManager.py:174` | missing-argument, unexpected-keyword ×2 | `OperationException(code=..., body=...)`: у конструктора нет таких параметров. Тот же баг, исправлен так же |
| `ApiClient.py:31, 33` | unknown-name `timeout`, bad-argument-type `'5'` | мёртвый отладочный блок, удалён (раздел 4) |
| `ApiClient.py:41` | bad-override-param-name | в интерфейсе `IAccountDataSource.deposit(login, session, balance)`, а в `ApiClient.deposit(login, session, amount)`. Параметр переименован в `amount` и в интерфейсе, и в реализации: это сумма операции, а не баланс. Вызовы везде позиционные, тесты не затронуты |
| `Client.py:23, 40, 58` | bad-index: `Collection[OperationException]` | `get_exceptions` объявлен как `-> Collection[...]`, а `Client` делает срез `[size:]`. Фактически метод возвращает `list`, тип возврата исправлен на `list[OperationException]` |

Дополнительно, чтобы типы были явными:

- В `AccountManager.__init__` раньше атрибуты создавались как `Optional[...] = None` и заполнялись в `init()`. Из-за этого в `call_*` стояли `assert self.server_auth_data is not None` только ради сужения типа (bandit B101, раздел 8). Теперь `__init__` проверяет аргументы и сразу сохраняет их в атрибуты с типом без `Optional`.
- Предопределённые экземпляры ответов объявлены как `ClassVar["OperationResponse"]` вместо `= None`.
- Добавлены аннотации параметров и возвращаемых значений во всех публичных методах.
- Установлен пакет `types-requests`. Без него pyrefly выдаёт предупреждение `untyped-import` на `import requests`.

`# type: ignore` нигде не используется.

После:

```text
$ pyrefly check --config pyrefly.toml
 INFO Checking project configured at `pyrefly.toml`
 INFO 0 errors
```

## 7. vulture (src)

До (34 находки после исправления отступа). Разбор по группам.

Настоящий мёртвый код, удалён:

| Находка | Решение |
|---|---|
| `Account.py:60` unreachable code after `return` (`return 42`) | удалено |
| `OperationResponse.py:70` unsatisfiable `if` (`elif False: return 42`) | удалено |
| `OperationResponse.py:114` unused function `helper_function` и `:117` unreachable code | удалено |
| unused import: `atexit`, `Dict`, `closing`, `urlencode`, `Union`, `javaobj`, `JavaInt` | удалено (то же, что F401) |
| `ApiClient.py:93` unused method `ping_server` | удалено. Метод нигде не вызывался, команда `ping -1` к тому же некорректна, и там был `shell=True` (bandit B602) |
| `Client.py:16` unused method `get_account_manager` | удалено. Комментарий говорил «только для тестов», но ни один тест его не вызывает |
| 8 unused variable `*_RESPONSE` в `OperationResponse` и 8 парных unused attribute | удалены предопределённые экземпляры, которые нигде не используются. Оставлены `NOT_LOGGED_RESPONSE` и `CONNECTION_ERROR_RESPONSE`, их использует `Account` |
| `ApiClient.py:96`, `IAuthorizationSource.py:20` unused variable `retry_count` (100%) | параметр был в сигнатуре, но не использовался. `ping` переписан и теперь делает до `retry_count` попыток (раздел 8) |

Что исчезло само после исправлений:

- `unused method 'get_login' / 'get_active_session' / 'init_data_storage'` (60%) были видны, пока `AccountManager.py` не разбирался. После исправления отступа vulture видит их вызовы.
- `unused class 'Client'` (60%) пропал после рефакторинга: статические методы `Client` вызывают `Client._unwrap_value`, и vulture видит использование имени. В белый список класс не добавлялся.
- После рефакторинга vulture показал `unused attribute '_private_key'` в `Account`. Атрибут заполнялся 256 строками и больше нигде не читался: ни в `src`, ни в тестах, ни при общении с сервером. Это мёртвый код, он удалён. Заодно ушли F821 `random`, ошибки pyrefly и bandit B311 на этих строках.

Белый список `vulture_whitelist.py` содержит ровно две записи:

```python
IAuthorizationSource.ping
ApiClient.ping
```

`ping(host, retry_count)` объявлен абстрактным методом в интерфейсе `IAuthorizationSource`, то есть это часть публичного контракта клиента. Внутри `src` его никто не вызывает, поэтому vulture считает метод неиспользуемым (60%). Удалять его нельзя: это сломало бы интерфейс. Метод покрыт тестами `tests/ru/hse/client/TestApiClientPing.py`. Порог `--min-confidence` не поднимался, чтобы не скрыть другие находки.

После:

```text
$ python -m vulture src vulture_whitelist.py
(пустой вывод, код 0)
```

## 8. bandit (src)

Запуск без фильтрации по уровню и без конфигурации. До (после исправления отступа) 16 проблем:

| Правило | Уровень | Где | Суть | Исправление |
|---|---|---|---|---|
| B602 | High | `ApiClient.py:94` | `Popen(f"ping -1 {host}", shell=True)` | метод удалён как мёртвый |
| B602 | High | `ApiClient.py:97` | `Popen(f"ping -c 1 {host}", shell=True)` в `ping` | см. ниже |
| B501 | High | `ApiClient.py:53` | `requests.post(..., verify=False)` в `deposit` | `verify=False` убран |
| B113 | Medium ×6 | все `requests.post` в `ApiClient` | запрос без таймаута | общий метод `_post` с `timeout=REQUEST_TIMEOUT` |
| B311 | Low | `Account.py:15` | `random.Random(hash(login))` для «приватного ключа» | код удалён (мёртвый, см. раздел 7) |
| B403 | Low | `OperationResponse.py:2` | импорт `pickle` | заменён на `json` |
| B404 | Low | `ApiClient.py:4` | импорт `subprocess` | `subprocess` больше не нужен |
| B107 | Low | `AccountManager.py:29` | `get_encoded_password(password: str = "")`, пустая строка как пароль по умолчанию | значение по умолчанию убрано, все вызовы передают пароль явно |
| B101 | Low ×3 | `AccountManager.py:98, 118, 139` | `assert` в рабочем коде (при `python -O` удаляется) | атрибуты стали не-Optional, проверка перенесена в `__init__` (раздел 6) |

Подробнее о трёх содержательных случаях.

Внедрение команд в `ping` (B602, CWE-78). Хост подставлялся в строку shell-команды. Вызов `ping("x; rm -rf ~", 1)` выполнил бы вторую команду. Вариант «убрать `shell=True` и передать список аргументов» снимает B602, но оставляет B404/B603/B607 (Low), а их без `# nosec` не убрать. Поэтому я переписала метод без внешнего процесса: `ping` делает до `retry_count` попыток TCP-подключения к `host` на порт API-сервера (порт берётся из URL клиента) с таймаутом 3 секунды. Для HTTP-клиента это даже точнее, чем ICMP: ICMP часто закрыт файрволом, и ответ на ping не означает, что сервер принимает HTTP. Поведение покрыто тремя тестами: доступный порт, закрытый порт и строка с `; echo injected`, которая теперь просто не резолвится как имя хоста.

`verify=False` (B501, CWE-295). Отключение проверки TLS-сертификата в `deposit` позволяет атаке «человек посередине» подменить ответ сервера. Причём только в одном методе из шести, то есть это не осознанная настройка, а ошибка. Параметр удалён, используется проверка по умолчанию.

`pickle` (B403, CWE-502). `_response_to_string` сериализовал тело ответа через `pickle.dumps`. Сам `dumps` не опасен, опасен `pickle.loads` на данных из сети, но формат pickle в протоколе провоцирует именно такую ошибку в будущем. К тому же формат был несимметричным: обратный разбор `_response_from_string` читает Java-сериализацию через `javaobj`, и строку, созданную через pickle, он прочитать не мог. Сервер тоже ожидает Java-формат. То есть совместимость, которую можно было бы потерять, не существовала. Я заменила pickle на JSON в base64: формат безопасный и предсказуемый. Для несериализуемых объектов по-прежнему бросается `RuntimeError("Serialization error: ...")`. Разбор ответов сервера (`javaobj`) не трогала. Добавлены тесты на реальные ответы сервера (Java `Long` и `Double`) и на сериализацию.

Таймауты (B113, CWE-400). Без таймаута зависший сервер блокирует клиента навсегда. Все шесть методов `ApiClient` дублировали один и тот же код запроса, поэтому он вынесен в `_post`, где задан `timeout=(5, 30)` (5 секунд на подключение, 30 на чтение). Заодно `except Exception` сужен до `requests.RequestException`, чтобы ошибки программиста не превращались молча в UNDEFINED_ERROR.

После:

```text
$ python -m bandit -r src
Test results:
	No issues identified.
Code scanned:
	Total lines of code: 554
	Total lines skipped (#nosec): 0
```

В `src` нет ни одного `# nosec` и нет конфигурации bandit.

Замечание вне зоны bandit: `get_encoded_password` возвращает `"encoded_" + пароль`, то есть пароль уходит на сервер почти открытым текстом. Сервер сам хэширует пароли (в его зависимостях есть jbcrypt), и смена схемы сломала бы вход для уже зарегистрированных пользователей, поэтому я её не меняла. Защиту передачи должен давать HTTPS, а его проверку как раз ломал `verify=False`.

## 9. pytest

До: 4 ошибки на этапе сбора (IndentationError при импорте `AccountManager`), не запустился ни один тест.

После исправления отступа: 60 failed, 11 passed. Причины:

- 58 тестов: `NameError: name 'random' is not defined` в `Account.__init__`;
- 1 тест: `TypeError: 'str' object is not callable` из `OperationResponse.__str__` (`return sb()`);
- 1 тест: `<exception str() failed>`, та же причина в `__str__`.

После всех исправлений:

```text
============================== 91 passed in 6.52s ==============================
```

Было 71 тест, добавлено 20:

- `tests/ru/hse/TestOperationResponse.py` (15 тестов): разбор всех трёх режимов протокола, в том числе на реальных ответах сервера; некорректный ввод; сериализация в JSON; `__str__` с телом (тот самый баг `sb()`); `OperationException`.
- `tests/ru/hse/client/TestApiClientPing.py` (3 теста): новый `ping`.
- `tests/ru/hse/client/TestSessionZero.py` (2 теста): регистрация и выход с номером сессии 0 (см. ниже).

Отдельно пришлось исправить нестабильный системный тест. При полном прогоне `test_client_register_success` иногда падал с `404 Not Found for url: http://localhost:7000/register` (примерно 1 раз из 5). Фикстура ждала только открытия порта 7000, а Javalin открывает порт чуть раньше, чем регистрирует обработчики. В фикстуру добавлено ожидание `_wait_routes`: она шлёт `POST /login` с пустым телом, пока ответ не перестанет быть 404. После этого 16 полных прогонов подряд прошли без падений. Для CI это важно: случайно падающий тест сделал бы цепочку нестабильной.

Ещё одна ошибка нашлась при проверке на чистой копии репозитория, то есть в тех же условиях, что в CI. Сервер хранит пользователей в файловой базе HSQLDB рядом с jar, и в CI она каждый раз создаётся заново. Первая сессия в пустой базе получает номер 0. В `AccountManager.call_register` стояла проверка `if answer and isinstance(answer, int)`, а в `call_logout` проверка `if not session`. Для сессии 0 обе считали, что сессии нет: регистрация возвращала INCORRECT_RESPONSE, `Client.register` возвращал None, и `test_client_register_success` падал. Локально это не проявлялось, потому что база после прошлых запусков уже содержала сессии с ненулевыми номерами. Исправление: в `call_register` осталась только проверка типа (как в `call_login`), в `call_logout` проверка `session is None`. В двух системных тестах проверка `assert account.active_session` по той же причине заменена на `assert account.active_session is not None`: номер 0 корректен, а тест проверяет, что сессия выдана. Добавлены два unit-теста на сессию 0. Файлы базы (`server/accounts.*`) добавлены в `.gitignore`.

## 10. Анализ tests/ инструментами vulture и bandit

Оба запуска входят в workflow как дополнительные шаги и тоже должны вернуть 0.

### vulture tests

До: 118 находок. Классификация:

| Находка | Кол-во | Вид | Решение |
|---|---|---|---|
| unused attribute `return_value` | 78 | ложное срабатывание | белый список |
| unused attribute `side_effect` | 5 | ложное срабатывание | белый список |
| unused method `server_for_tests` | 1 | ложное срабатывание | белый список |
| unused variable `encoded_password` | 28 | реальный мёртвый код | удалено |
| unused variable `encodedIncorrect` | 3 | реальный мёртвый код | удалено |
| unused variable `manager` | 1 | реальный мёртвый код | удалено |
| unused attribute `activeSession` | 1 | реальная ошибка в тесте | исправлено |

Почему это ложные срабатывания:

- `return_value` и `side_effect` у моков. Тест присваивает `self.auth_source.login.return_value = ...`, а читает это значение сам `unittest.mock`, когда код вызывает `login()`. vulture анализирует только исходники проекта и видит одну запись без чтения. Без этих присваиваний моки возвращали бы `MagicMock`, и тесты потеряли бы смысл.
- `server_for_tests` объявлен как `@pytest.fixture(autouse=True)`. Pytest вызывает такие фикстуры сам для каждого теста модуля, по имени их никто не упоминает.

Эти три имени записаны в `vulture_whitelist_tests.py`. Он отдельный от `vulture_whitelist.py`, чтобы исключения для тестов не влияли на анализ `src`.

Почему остальное настоящий мёртвый код:

- `encoded_password = AccountManager.get_encoded_password(...)` и `encodedIncorrect = ...`: значение вычисляется и нигде не используется. Похоже на остатки перевода тестов с Java, где закодированный пароль, видимо, передавался в мок. Здесь моки настроены без проверки аргументов. Строки удалены, после этого неиспользуемыми стали импорты `AccountManager` в двух файлах, их я тоже убрала.
- `manager = None` в `test_account_manager_init_null_argument_first`: переменная не используется. Удалена вместе с соседней `data_source = "some_data_source"`, которая тоже не используется (vulture её не показал, потому что сопоставляет имена по всему проекту, а `data_source` используется в других местах).
- `a.activeSession = session_id` в `test_client_logout_not_logged_local`: это опечатка (camelCase из Java). У `Account` атрибут называется `active_session`, и присваивание создавало новый атрибут, который никто не читает. Тест проходил случайно: аккаунта нет в кэше менеджера, поэтому NOT_LOGGED возвращается до проверки сессии. Исправлено на `active_session`, тест проверяет то, что задумано.

После:

```text
$ python -m vulture tests vulture_whitelist_tests.py
(пустой вывод, код 0)
```

Без белого списка остаются только 87 ожидаемых ложных срабатываний (86 на атрибутах моков с учётом новых тестов и 1 на фикстуре) (`docs/logs/3_after/vulture_tests_nowhitelist.txt`).

### bandit tests

До: 182 проблемы:

| Правило | Кол-во | Вид | Решение |
|---|---|---|---|
| B101 assert_used | 142 | ложное срабатывание | отключено в `bandit-tests.yaml` |
| B105 hardcoded_password_string | 33 | ложное срабатывание | отключено в `bandit-tests.yaml` |
| B311 random | 2 | ложное срабатывание | отключено в `bandit-tests.yaml` |
| B404 import subprocess | 1 | ложное срабатывание | отключено в `bandit-tests.yaml` |
| B603 subprocess без shell | 1 | ложное срабатывание | отключено в `bandit-tests.yaml` |
| B110 try/except/pass | 2 | реальная проблема | исправлено |
| B607 процесс по частичному пути | 1 | реальная проблема | исправлено |

Обоснование для каждого правила в конфиге:

- B101: `assert` в pytest и есть механизм проверки. Предупреждение о том, что `python -O` удалит assert, к тестам не относится: pytest с `-O` не запускают, а сам pytest переписывает assert на этапе импорта.
- B105: `"somePassword"`, `"wrongPassword"` это входные данные для моков и тестового сервера, а не секреты.
- B311: `random.randint(0, 2000)` нужен, чтобы логины в системных тестах не повторялись между запусками. Криптостойкость здесь не нужна.
- B404, B603: фикстура запускает тестовый сервер `java -jar HomeTask04Java.jar`. Аргументы фиксированы, пользовательского ввода нет, `shell` не используется. Правило B602 (`shell=True`) в конфиге остаётся включённым, так что опасный вариант bandit по-прежнему поймает.

Что исправлено в фикстуре `TestServerClientSystem.server_for_tests`:

- B110: остановка сервера была написана как вложенные `try: ... except Exception: pass`, которые глотали любые ошибки, включая ошибки в самом коде. Теперь это функция `_stop_server` с `contextlib.suppress(OSError, ValueError)` для записи `stop` в stdin и явной обработкой `subprocess.TimeoutExpired`: если сервер не остановился за 5 секунд, процесс убивается.
- B607: `Popen(["java", ...])` запускал то, что первым найдётся в PATH. Теперь путь получается через `shutil.which("java")`, и если java не найдена, тест падает с понятным сообщением.
- Попутно: вывод сервера шёл в `PIPE`, который никто не читал. При большом логе буфер мог заполниться, и сервер бы завис. Заменено на `DEVNULL`. Добавлено ожидание готовности маршрутов (раздел 9). Остановка сервера перенесена в `finally`, чтобы процесс не оставался висеть, если ожидание запуска упало.

`bandit-tests.yaml` применяется только к `tests/`, для `src` bandit запускается без конфигурации. Inline-директив `# nosec` нет ни в `src`, ни в `tests`.

После:

```text
$ python -m bandit -r tests -c bandit-tests.yaml
Test results:
	No issues identified.
```

Без конфига после исправлений остаются только ожидаемые ложные срабатывания: B101 173 (выросло из-за новых тестов), B105 33, B311 2, B404 1, B603 1 (`docs/logs/3_after/bandit_tests_noconfig.txt`).

## 11. Изменения конфигурации и все исключения

| Файл | Что | Зачем |
|---|---|---|
| `.flake8` | `max-line-length = 88` | flake8 по умолчанию требует 79 символов, black форматирует под 88. С 79 шаги 1 и 2 противоречили бы друг другу: black оставлял бы строки 80–88 символов, а flake8 на них падал. 88 это значение, которое рекомендует документация black. Больше в `.flake8` ничего нет, ни одно правило не отключено |
| `pyproject.toml` | `[tool.black] line-length = 88`, `target-version = ["py313"]` | явно фиксирует то же число, что в `.flake8`, и версию Python, на которой работает CI |
| `pyrefly.toml` | без изменений | использован файл из архива, как требует задание |
| `vulture_whitelist.py` | 2 записи: `IAuthorizationSource.ping`, `ApiClient.ping` | метод публичного интерфейса, вызывается не из `src` (раздел 7) |
| `vulture_whitelist_tests.py` | `return_value`, `side_effect`, `server_for_tests` | ложные срабатывания на моках и фикстуре (раздел 10) |
| `bandit-tests.yaml` | skips B101, B105, B311, B404, B603 | только для `tests/`, каждое правило обосновано (раздел 10) |
| `requirements-dev.txt` | анализаторы с зафиксированными версиями, `types-requests` | одинаковый результат локально и в CI; заглушки типов убирают предупреждение pyrefly |
| `requirements.txt` | добавлен перевод строки в конце | версии зависимостей не менялись |
| `.gitattributes` | `eol=lf` | исходники в архиве были с CRLF, в репозитории концы строк единые |
| `.gitignore` | `__pycache__`, `reports/`, `.idea/` | в архиве лежали `.pyc` в `src/ru/hse/client/__pycache__` и файлы IDE, в репозиторий они не попадают |

Директив `# noqa`, `# type: ignore`, `# nosec` в коде нет ни одной (проверено `grep -rn "noqa\|type: ignore\|nosec" src tests`).

## 12. Где поведение кода изменилось

Почти все правки сохраняют поведение, это подтверждают все 71 исходный тест (они проходят после изменений). Ниже места, где поведение изменилось намеренно:

1. `ApiClient.ping` больше не вызывает системный `ping` через shell, а проверяет TCP-подключение к порту API, до `retry_count` попыток. Причина: внедрение команд (раздел 8).
2. `ApiClient.deposit` проверяет TLS-сертификат (убран `verify=False`). Для `http://` ничего не меняется.
3. Все запросы `ApiClient` имеют таймаут; ошибки, не связанные с сетью, больше не превращаются молча в UNDEFINED_ERROR.
4. `ApiClient.withdraw` раньше на любом запросе падал на `NameError: timeout` и возвращал UNDEFINED_ERROR. Теперь он работает (проверено вручную на сервере: пополнение 100, снятие 30, баланс 70, попытка снять 1000 даёт NO_MONEY).
5. `to_result_string` кодирует тела, не являющиеся строкой или ответом, через JSON вместо pickle (раздел 8).
6. При неожиданном коде ответа сервера `AccountManager` раньше падал с `TypeError` в конструкторе `OperationException`, теперь корректно регистрирует ошибку INCORRECT_RESPONSE.
7. `print(response)` с непустым телом раньше падал с `TypeError`, теперь печатает текст.
8. `AccountManager.init()` удалён. Он вызывался только из конструктора; повторный вызов всегда давал ALREADY_INITIATED. Проверка на `None` перенесена в `__init__`.
9. `Client("http://...", data_source)` с URL и непустым вторым аргументом теперь бросает `TypeError`. Раньше в этом случае строка URL передавалась в `AccountManager` как источник авторизации, и клиент ломался при первом же запросе.
10. Удалены `Account._private_key`, `ApiClient.ping_server`, `Client.get_account_manager`, `OperationResponse.helper_function` и 8 неиспользуемых предопределённых ответов: всё это нигде не использовалось.
11. Номер сессии 0 теперь считается обычной сессией при регистрации и выходе (раньше он считался отсутствием сессии, раздел 9).
12. `OperationResponse.from_string` для неизвестного режима кодирования теперь всегда возвращает UNDEFINED_ERROR. Раньше на некоторых искажённых строках (например, `"0|45"`) он мог вернуть ответ с произвольным кодом. Для корректных строк сервера результат тот же.

## 13. Итог и локальный запуск

Итоговый запуск всей цепочки (`docs/logs/3_after/`, тот же порядок и те же команды, что в CI):

| Шаг | Код |
|---|---|
| 1. black | 0 |
| 2. flake8 | 0 |
| 3. CCR001 | 0 |
| 4. pyrefly | 0 |
| 5. vulture | 0 |
| 6. bandit | 0 |
| доп. vulture tests | 0 |
| доп. bandit tests | 0 |
| pytest | 0 (91 passed) |

Цепочка проверена на повторный проход: после правок для поздних шагов (pyrefly, vulture, bandit) ранние шаги (black, flake8, CCR001) перезапускались и оставались зелёными. Итоговая проверка сделана на чистой копии репозитория и в новом виртуальном окружении, куда зависимости ставились только из `requirements*.txt`, как в CI.

Как повторить локально (нужны Python 3.13 и Java 17+):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m black --check --diff src tests ci vulture_whitelist.py vulture_whitelist_tests.py
python -m flake8 src --extend-ignore=CCR001
python -m flake8 src --select=CCR001 --max-cognitive-complexity=7
pyrefly check --config pyrefly.toml
python -m vulture src vulture_whitelist.py
python -m bandit -r src
python -m vulture tests vulture_whitelist_tests.py
python -m bandit -r tests -c bandit-tests.yaml
python -m pytest -v
```
