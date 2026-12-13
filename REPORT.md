# Домашнее задание 6. Статический анализ и CI

Репозиторий: https://github.com/VishupHell/QAAT

Отчёт состоит из двух частей:

* **Фактическая часть** — артефакт `static-analysis-report` последнего запуска
  workflow в GitHub Actions (файл `static-analysis-report.md` и сырые выводы
  шагов в `reports/`). Он же публикуется в Job Summary запуска. Копия
  приложена в папке `ci-artifact/`.
* **Аналитическая часть** — этот документ: выводы анализаторов до и после,
  обоснование каждого изменения и каждого исключения. Полные выводы
  сохранены в `docs/before/` (исходный код) и `docs/after/` (итоговый код).

## 1. Инструменты и CI

| Шаг | Инструмент | Версия | Команда |
|---|---|---|---|
| 1 | black | 26.12.0 | `black --check --diff src tests` |
| 2 | flake8 | 7.5.0 | `flake8 src --extend-ignore=CCR001` |
| 3 | flake8-cognitive-complexity | 0.1.0 | `flake8 src --select=CCR001 --max-cognitive-complexity=7` |
| 4 | pyrefly | 1.5.3 | `pyrefly check` (выданный `pyrefly.toml` не изменялся) |
| 5 | vulture | 2.16 | `vulture src vulture_whitelist.py` |
| 6 | bandit | 1.9.4 | `bandit -r src` (без фильтрации по severity/confidence) |
| — | pytest | 8.1.1 | `pytest -v` |

Дополнительно, по требованию задания проанализировать тесты:
`vulture tests vulture_whitelist.py` и `bandit -r tests -c bandit-tests.yaml`.

Версии зафиксированы в `requirements-dev.txt`, туда же добавлен пакет
`types-requests`: без него pyrefly выдавал предупреждение
`Cannot find type stubs for module requests` и не проверял типы вызовов
`requests`.

**Workflow** `.github/workflows/static-analysis.yml`:

* запускается на `push` и `pull_request`, `ubuntu-latest`;
* ставит Python 3.13 и JDK 17 (Temurin) — Java нужна системным тестам, которые
  поднимают сервер `server/HomeTask04Java.jar`;
* устанавливает зависимости из `requirements-dev.txt`;
* выполняет шаги строго по порядку, каждый — отдельным шагом job. Падение
  шага останавливает цепочку: нет ни `continue-on-error`, ни `|| true`;
* каждый шаг запускается через `ci/report.py run`: скрипт выводит в консоль
  вывод инструмента, сохраняет его вместе с кодом возврата и временем в
  `reports/NN.json` и завершается с **тем же кодом возврата**, что и
  инструмент. Поэтому обёртка не может «позеленить» упавшую проверку;
* в конце шаги с `if: always()` собирают `static-analysis-report.md`
  (таблица шагов и их выводы), публикуют его в Job Summary и загружают
  артефактом. `always()` стоит только у шагов отчёта: так отчёт появляется и
  при падении, и в нём видно, на каком шаге остановилась цепочка;
* последним шагом цепочки black и flake8 запускаются повторно: изменения на
  поздних шагах не должны ломать ранние.

Ту же цепочку локально запускает `ci/run_all.sh`.

## 2. Сводка: до и после

| Шаг | До | После |
|---|---|---|
| black | 12 файлов требуют форматирования, 1 не разбирается (IndentationError) | 16 файлов без изменений |
| flake8 | 56 замечаний (из них E999 — файл не разобран, F821 ×2) | 0 |
| CCR001 | 4 функции сложнее 7 (максимум 11) | 0 (максимум 7) |
| pyrefly | 39 ошибок, 1 предупреждение | 0 ошибок |
| vulture src | 39 находок (1 — синтаксическая ошибка) | 0 |
| vulture tests | 117 находок | 0 |
| bandit src | 12 находок (3 High, 6 Medium, 3 Low); AccountManager.py пропущен из-за синтаксической ошибки | 0, без единого `# nosec` |
| bandit tests | 182 находки | 0 (2 обоснованных `# nosec`, 2 проверки отключены конфигом) |
| pytest | 0 тестов: 4 ошибки сбора (IndentationError) | 71 passed (69 без сервера + 2 системных с Java-сервером) |

## 3. Найденные дефекты

Важнее всего не стилистика, а реальные ошибки, которые нашли анализаторы.
Из-за любой из них код падал при выполнении или работал неверно.

| # | Дефект | Где | Кто нашёл |
|---|---|---|---|
| 1 | Неверный отступ `call_register`: модуль не импортируется, не собирается ни один тест | `AccountManager.py:117` | black (первым), flake8 E999, pyrefly, vulture, bandit, pytest |
| 2 | `random` используется, но не импортирован (импортирован `string`) — `NameError` при создании любого `Account` | `Account.py:15` | flake8 F821, pyrefly |
| 3 | Неопределённая переменная `timeout` в `withdraw` | `ApiClient.py:31` | flake8 F821, pyrefly |
| 4 | `time.sleep("5")` — строка вместо числа, `TypeError` | `ApiClient.py` | pyrefly |
| 5 | `return sb()` — вызов строки, `TypeError` в `__str__` | `OperationResponse.py` | pyrefly |
| 6 | `helper_function()` объявлен без `self` | `OperationResponse.py` | pyrefly |
| 7 | `OperationException(code, response)` и `OperationException(code=..., body=...)` при конструкторе `__init__(self, resp)` — `TypeError` в ветках обработки ошибок | `AccountManager.py` | pyrefly |
| 8 | Ветка таймаута в `withdraw` неявно возвращала `None`, вызывающий код падал на `response.code` | `ApiClient.py` | pyrefly |
| 9 | `ping`/`ping_server`: `subprocess.Popen(f"ping ... {host}", shell=True)` — внедрение команд | `ApiClient.py` | bandit B602 |
| 10 | HTTP-запросы без таймаута: клиент зависает навсегда, если сервер не отвечает | `ApiClient.py` ×6 | bandit B113 |
| 11 | `verify=False` в `deposit` | `ApiClient.py` | bandit B501 |
| 12 | Опечатка в тесте: `a.activeSession = ...` вместо `active_session` — тест проверял не то состояние | `TestServerlessClientIntegrationAuth.py` | vulture (tests) |
| 13 | Сессия `0` от сервера отклонялась: `if answer and isinstance(answer, int)` (0 — ложное значение) | `AccountManager.call_register` | системные тесты в CI |

## 4. Разбор по шагам

### Шаг 1. black

**До** (`docs/before/1_black.txt`): 12 файлов требуют форматирования,
`AccountManager.py` не разбирается:

```
error: cannot format src/ru/hse/client/AccountManager.py: cannot use --safe with this file;
failed to parse source file AST: unindent does not match any outer indentation level (<unknown>, line 117)
12 files would be reformatted, 4 files would be left unchanged, 1 file would fail to reformat.
```

**Что сделано:**

* вручную исправлен отступ метода `call_register` (дефект №1). Black
  форматирует только синтаксически корректный код, поэтому эту ошибку
  нужно было исправить до запуска форматирования;
* затем `black src tests` отформатировал все файлы: двойные кавычки,
  перенос строк длиннее 88 символов, завершающие запятые, пробел после `#`
  в комментариях, перевод строки в конце файла.

Изменения black чисто стилистические и поведение не меняют.

**После:** `All done! 16 files would be left unchanged.`

### Шаг 2. flake8

**До** (`docs/before/2_flake8.txt`), по кодам: E501 ×35, F401 ×7, W292 ×7,
F821 ×2, E203, E303, E305, W293, E999. Из-за E999 `AccountManager.py` не
анализировался совсем. После исправления отступа в нём появились ещё
4 F401 и F811.

**Что сделано:**

* **F821 ×2 — настоящие ошибки.** В `Account.py` `import string` заменён на
  `import random` (дефект №2). Неопределённый `timeout` в `withdraw`
  (дефект №3) убран, обработка таймаута доведена до конца на шагах 4 и 6;
* **F401 / F811** — неиспользуемые импорты удалены: `atexit`, `threading`,
  `collections`, `Dict`, повторный `Lock` в `AccountManager.py`; `closing`,
  `urlencode` в `ApiClient.py`; `Optional`, `Union`, `javaobj`, `JavaInt` в
  `OperationResponse.py`;
* **W292, W293, E303, E305** исправил black на шаге 1;
* **E501 ×35** — конфликт flake8 с black: black переносит строки по ширине
  88, а flake8 по умолчанию требует 79. Это исключение, см. раздел 5;
* **E203** (пробел перед `:` в срезе `string[ind + 1 :]`) — тоже конфликт с
  black, который сам ставит этот пробел. Исключение здесь не добавлялось:
  разбор строки в `OperationResponse.from_string` переписан через
  `str.partition`. Срезов с выражениями не осталось, код стал проще. Поведение
  проверено на корректных, вложенных и некорректных строках.

Подавлять E203 через конфиг было бы ненадёжно: `--extend-ignore` в
командной строке **перезаписывает** `extend-ignore` из `.flake8`. Это
проверено экспериментом.

**После:** пустой вывод.

### Шаг 3. Когнитивная сложность (CCR001, порог 7)

**До** (`docs/before/3_ccr.txt`):

```
src/ru/hse/Account.py:25:5: CCR001 Cognitive complexity is too high (11 > 7)    # withdraw
src/ru/hse/Account.py:49:5: CCR001 Cognitive complexity is too high (8 > 7)     # deposit
src/ru/hse/Account.py:69:5: CCR001 Cognitive complexity is too high (9 > 7)     # get_balance
src/ru/hse/OperationResponse.py:56:5: CCR001 Cognitive complexity is too high (8 > 7)  # from_string
```

**Что сделано:**

* В `withdraw`, `deposit` и `get_balance` повторялась одна и та же цепочка
  проверок кода ответа хранилища: `CONNECTION_ERROR`, `NOT_LOGGED`,
  `UNDEFINED_ERROR`, `SUCCEED` с проверкой типа тела. Она вынесена в
  `Account.__check_response`. Метод возвращает готовый ответ или `None`,
  если код должен обработать сам вызывающий метод. Поведение сохранено:
  коды ответа взаимоисключающие, порядок проверок роли не играет. Попутно
  из `deposit` ушла недостижимая строка `return 42` после `return`.
* В `from_string` удалена ветка `elif False: return 42`. Она никогда не
  выполняется (vulture: *unsatisfiable 'if' condition*), но добавляла
  сложность.

**Итоговая сложность:** `withdraw` 7, `deposit` 3, `get_balance` 4,
`__check_response` 6, `from_string` 7.

**Взаимодействие с шагом 4.** Сначала в отдельный метод выносились и проверки
`self.storage is None`. Из-за этого pyrefly перестал понимать, что ниже
`storage` не `None` (`Object of class NoneType has no attribute withdraw`):
сужение типа работает только внутри одной функции. Поэтому эти две проверки
возвращены в методы, а вынесена только проверка кодов ответа. Сложность при
этом осталась в пределах порога. Вывод: цепочку нужно прогонять целиком,
исправление под один анализатор может сломать другой.

**После:** пустой вывод.

### Шаг 4. pyrefly

**До** (`docs/before/4_pyrefly.txt`): `39 errors (1 warning)`. Около
половины — следствие синтаксической ошибки: 6 `parse-error` и 17
`missing-attribute` вида «у `AccountManager` нет `register_exception`», потому
что тело класса обрывалось на строке 117. После исправления отступа
остались ошибки, указывающие на настоящие дефекты.

**Что сделано:**

| Ошибка pyrefly | Решение |
|---|---|
| `Could not find name random` / `timeout` | дефекты №2, №3 (см. шаг 2) |
| `Expected a callable, got str` — `return sb()` | `return sb` (дефект №5) |
| `helper_function must accept the instance` | исправлено, позже метод удалён как мёртвый код (шаг 5) |
| `Expected 1 positional argument, got 2` / `Unexpected keyword argument code, body` в `OperationException(...)` | передаётся `OperationException(OperationResponse(INCORRECT_RESPONSE, response))` — исходная задумка «обернуть неизвестный ответ в INCORRECT_RESPONSE» сохранена (дефект №7) |
| `bad-argument-type` в `time.sleep("5")` | ветка переписана (дефекты №4, №8) |
| `Function declared to return OperationResponse, but one or more paths are missing an explicit return` (`withdraw`) | при таймауте возвращается `OperationResponse(CONNECTION_ERROR, ...)` — таймаут по смыслу ошибка связи; бессмысленный `sleep` перед отказом удалён |
| срез результата `get_exceptions()[size:]` при аннотации `Collection[...]` (у `Collection` нет среза) | `list(self.account_manager.get_exceptions())[size:]`. Во время выполнения метод и так возвращает `list`, так что это неточность типов, а не дефект: явное `list(...)` делает код корректным для любой реализации `Collection` |
| `ApiClient.deposit overrides parent class in an inconsistent manner` | имя параметра приведено к интерфейсу `IAccountDataSource` (`amount` → `balance`) |
| `Cannot set item in list[None]` | аннотация `list[str \| None]` (позже поле удалено, шаг 6) |
| `str \| None is not assignable to parameter password` | `get_encoded_password` возвращал `None` только для пустого пароля, а оба вызова стоят после проверки `if not login or not password`. `None` там невозможен, `Optional` в контракте был ложным. Функция теперь всегда возвращает `str` |
| `None` передаётся как `active_session` в `logout` | значение сохраняется в переменную, проверяется `is None` и передаётся дальше; повторного вызова геттера нет |
| `Cannot find type stubs for module requests` (warning) | установлен `types-requests` |

Ни одного `# type: ignore` / `# pyrefly: ignore` и ни одного `cast(...)` не
добавлено: каждая ошибка исправлена в коде или уточнением типов.

**После:** `INFO 0 errors`.

### Шаг 5. vulture

#### `vulture src`

**До** (`docs/before/5_vulture_src.txt`): 39 находок. Первая —
синтаксическая ошибка, неиспользуемые импорты закрыты на шаге 2. Каждая
оставшаяся находка проверена поиском по `src` и `tests`.

**Удалено как настоящий мёртвый код:**

| Находка | Обоснование |
|---|---|
| `helper_function` + `unreachable code after 'return'` (100%) | нигде не вызывается, `print` после `return` |
| 8 констант `ACCOUNT_MANAGER_RESPONSE`, `NO_USER_INCORRECT_PASSWORD_RESPONSE`, `UNDEFINED_ERROR_RESPONSE`, `SUCCEED_RESPONSE`, `NO_MONEY_RESPONSE`, `ENCODING_ERROR_RESPONSE`, `ALREADY_INITIATED_RESPONSE`, `NULL_ARGUMENT_EXCEPTION` | только объявляются и присваиваются, нигде не читаются ни в `src`, ни в `tests`; используемые `NOT_LOGGED_RESPONSE`, `INCORRECT_SESSION_RESPONSE`, `CONNECTION_ERROR_RESPONSE` оставлены |
| `ApiClient.ping_server`, `ApiClient.ping`, `IAuthorizationSource.ping`, `retry_count` (100%) | нигде не вызываются; параметр `retry_count` не используется. Оба метода выполняли `subprocess.Popen(f"ping ... {host}", shell=True)` — внедрение команд (bandit B602 ×2, B404), а в `ping_server` ещё и неверный ключ `ping -1`. Мёртвый и опасный код удалён, а не исправлен |
| `Client.get_account_manager` | комментарий «для тестов», но тесты его не используют |
| `if False:` в `from_string`, `return 42` в `deposit` | недостижимый код, удалён на шаге 3 |

**Ложное срабатывание (в whitelist):** класс `Client`. Это публичная точка
входа библиотеки. В `src` его никто не создаёт, потому что это верхний
уровень, но его используют потребители и тесты (26 вызовов `Client(...)`).
`vulture src` тесты не видит.

После шага 2 находки `get_login`, `get_active_session`, `init_data_storage`
и класс `Account` исчезли сами: они используются в `AccountManager.py`,
который до исправления отступа vulture разобрать не мог.

#### `vulture tests`

**До** (`docs/before/5_vulture_tests.txt`): 117 находок.

| Находки | Кол-во | Вывод |
|---|---|---|
| `unused attribute 'return_value'` / `'side_effect'` | 83 | **ложные срабатывания**: это настройка `unittest.mock` (`mock.login.return_value = ...`), значения читает сама библиотека mock → whitelist |
| `unused method 'server_for_tests'` | 1 | **ложное срабатывание**: pytest-фикстура `autouse=True`, её вызывает pytest → whitelist |
| `unused variable 'encoded_password'` / `'encodedIncorrect'` / `'manager'` | 32 | **настоящий мёртвый код**: значения вычисляются и не используются → удалены (вместе с переменной `data_source` и двумя импортами `AccountManager`, ставшими лишними) |
| `unused attribute 'activeSession'` | 1 | **ошибка в тесте** (дефект №12): опечатка вместо `active_session`. Python молча создавал новый атрибут, тест проходил случайно → исправлено |

**Ограничение vulture, замеченное попутно.** flake8 на тестах (F841)
находит ещё ~10 неиспользуемых локальных переменных (`init_balance`,
`start_balance`), которые vulture пропускает. vulture сопоставляет имена по
всему проекту: если имя где-то читается, ни одно его присваивание не
считается мёртвым. По той же причине он не заметил мёртвую пару
`OperationResponse.to_result_string` ↔ `OperationException.to_result_string`:
методы ссылаются друг на друга (см. шаг 6).

**После:** пустой вывод для `src` и `tests`.

### Шаг 6. bandit

#### `bandit -r src`

**До** (`docs/before/6_bandit_src.txt`): 12 находок; `AccountManager.py`
пропущен (*syntax error while parsing AST*). B602 ×2 и B404 закрыты
удалением `ping` на шаге 5. После исправления отступа в `AccountManager.py`
добавились B101 ×3 и B107.

| Находка | Решение и обоснование |
|---|---|
| **B113 ×6** `Call to requests without timeout` (Medium) | Шесть копий `requests.post(...)` + одинаковой обработки исключений сведены в один метод `ApiClient._post` с `timeout=REQUEST_TIMEOUT` (5 с на соединение, 30 с на чтение). Таймаут теперь во всех методах возвращает `CONNECTION_ERROR`, а не только в `withdraw`. Файл сократился с ~130 до ~55 строк. Клиент проверен на локальном HTTP-сервере: пути, тела запросов, ответ 500 → `UNDEFINED_ERROR`, таймаут и отказ соединения → `CONNECTION_ERROR` |
| **B501** `verify=False` (High) | убрано: отключать проверку сертификата незачем |
| **B101 ×3** `assert` в `call_register`/`call_login`/`call_logout` | при `python -O` assert вырезается, и проверка исчезает. Заменено на явную проверку `if self.server_auth_data is None: return OperationResponse(code=CONNECTION_ERROR)` — так же, как `Account` поступает при отсутствии хранилища. Pyrefly сужает тип и по такой проверке |
| **B107** `Possible hardcoded password: ''` | значение по умолчанию у `get_encoded_password(password)` убрано: все вызовы передают пароль явно, «пароль по умолчанию» не нужен |
| **B311** `random` в `Account` | поле `_private_key` нигде не читается. Это 256 «ключей» из некриптографического генератора с сидом `hash(login)`, то есть предсказуемые. Название обещает криптографию, которой нет. Поле удалено вместе с `import random` |
| **B403** `import pickle` | `pickle` использовался только в `_response_to_string` ← `to_result_string`, а эту пару методов никто не вызывает (vulture не заметил из-за взаимной ссылки). К тому же формат был несимметричен: сериализация через `pickle`, а `from_string` разбирает Java-сериализацию через `javaobj`, так что строку нельзя прочитать обратно. Мёртвый и некорректный код удалён |

В `src` нет ни одного `# nosec`.

**После:** `No issues identified.`

#### `bandit -r tests`

**До** (`docs/before/6_bandit_tests.txt`): 182 находки: B101 ×142,
B105 ×33, B110 ×2, B311 ×2, B404, B603, B607.

| Находка | Решение |
|---|---|
| B101 ×142 `assert_used` | **отключено в `bandit-tests.yaml`** (только для tests): assert — штатный механизм проверок pytest; риск B101 (вырезание при `-O`) к тестам не относится |
| B105 ×33 `hardcoded_password_string` | **отключено в `bandit-tests.yaml`**: `"somePassword"`, `"wrongPassword"` — тестовые данные для mock-сервера, а не учётные данные |
| B311 ×2 `randint` для логинов | заменено на `uuid4().hex[:16]`. Это не криптография, но `randint(0, 2000)` давал реальный шанс коллизии логинов между тестами. Длина ограничена 16 символами, потому что сервер хранит логин не длиннее 50 |
| B110 ×2 `except Exception: pass` при остановке сервера | заменено на конкретные исключения (`OSError` — сервер уже закрыл stdin; `TimeoutExpired` — не остановился вовремя), лесенка из четырёх вложенных `try` упрощена |
| B607 `java` по частичному пути | путь ищется через `shutil.which("java")`, при отсутствии Java — понятная ошибка |
| B404 `import subprocess`, B603 `Popen` без shell | **`# nosec B404`, `# nosec B603`** — единственные два подавления в проекте. Тест обязан запустить Java-сервер; аргументы фиксированы (абсолютный путь к `java`, имя jar из репозитория, номер порта от ОС), shell не используется, внешний ввод в команду не попадает. Обоснование — комментарием строкой выше (bandit читает текст после `# nosec` как список ID проверок) |

**После:** `No issues identified.`
(`Total potential issues skipped due to specifically being disabled: 2` — это два `# nosec` выше).

### Тесты

**До:** ни один тест не собирался (IndentationError). После исправления
отступа 58 из 69 тестов без сервера падали с `NameError: random` (дефект
№2). После шагов 2–4 все 69 проходят.

**Системные тесты** (`TestServerClientSystem`, 2 теста с настоящим
Java-сервером) впервые запустились в CI и упали:

```
OperationException: UNDEFINED ERROR[404 Client Error: Not Found for url: http://localhost:7000/register]
```

Разбор показал две проблемы:

1. **Фикстура проверяла только, что порт 7000 открыт, а не что на нём наш
   сервер.** Наш сервер 404 не выдаёт (в байткоде `ApiServer` нет вызовов
   `status()`, маршрут `/register` объявлен), значит, ответил посторонний
   процесс на занятом порту. Сервер принимает номер порта аргументом,
   поэтому фикстура теперь берёт свободный порт у ОС, ждёт ответа именно
   нашего сервера (`Server is online`) и при падении Java-процесса выводит его
   лог. Побочный эффект — тесты заработали и на macOS, где порт 7000 занят
   AirPlay Receiver.
2. **Дефект №13.** На первую регистрацию сервер выдаёт сессию `0`, а
   `call_register` проверял `if answer and isinstance(answer, int)` и
   отклонял её как некорректный ответ (в Java здесь, очевидно, была проверка
   `!= null`). В `call_login` такой ошибки не было. Та же ошибка была в тесте:
   `assert account.active_session` заменено на `is not None`.

**После:** `71 passed`.

## 5. Реестр исключений

Все места, где проверка ослаблена. Других нет: в `src` и `tests` нет ни
одного `# noqa`, `# type: ignore`, `# pyrefly: ignore`, а `# nosec` — только
два, перечисленные ниже.

| Где | Что | Почему |
|---|---|---|
| `.flake8` | `max-line-length = 88` | согласование с black, который форматирует по ширине 88. При 79 flake8 требует того, что black сразу же отменяет (35 × E501). Ограничение длины не отключено, а приведено к стандарту форматтера проекта |
| `vulture_whitelist.py` | `Client` | публичный класс-точка входа, используется вне `src` (тесты, потребители) |
| `vulture_whitelist.py` | `return_value`, `side_effect` | атрибуты `unittest.mock`, читаются библиотекой mock |
| `vulture_whitelist.py` | `server_for_tests` | pytest-фикстура, вызывается pytest |
| `bandit-tests.yaml` (только tests) | skip B101 | assert — механизм pytest |
| `bandit-tests.yaml` (только tests) | skip B105 | тестовые пароли для mock-сервера |
| `TestServerClientSystem.py` | `# nosec B404`, `# nosec B603` | запуск Java-сервера с фиксированными аргументами без shell |

Whitelist передаётся vulture явно и одинаков для `src` и `tests`. В нём
только проверенные имена, у каждой записи комментарий с причиной.

## 6. Выводы

* Анализаторы дополняют друг друга. Одна синтаксическая ошибка «ослепила»
  сразу flake8, pyrefly, vulture, bandit и pytest. Black её нашёл, но не
  смог исправить. Ошибки в типах (`sb()`, аргументы `OperationException`,
  `time.sleep("5")`) нашёл только pyrefly. Уязвимости — только bandit.
  Ошибку проверки `if answer` не нашёл ни один анализатор: её поймали только
  системные тесты.
* Исправление под один инструмент может сломать другой: рефакторинг под
  CCR001 нарушил сужение типов для pyrefly, удаление `sleep` оставило
  неиспользуемый импорт для flake8. Поэтому цепочка прогоняется целиком, а
  black и flake8 повторяются в конце.
* Находки vulture и bandit — это вопросы, а не приговоры. Из 117 находок
  vulture в тестах 84 оказались ложными, и для каждой нужно было понять,
  почему инструмент ошибся. А мёртвый код с взаимными ссылками vulture,
  наоборот, пропустил.
* Код стал меньше и проще: после форматирования black в `src` было 774
  строки, в итоге осталось 623 (удалено 233, добавлено 82). Ушёл мёртвый,
  дублирующийся и небезопасный код.
