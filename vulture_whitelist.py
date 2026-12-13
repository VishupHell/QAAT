"""Whitelist ложных срабатываний vulture.

Сюда внесены только имена, которые проверены вручную и используются в
местах, которых vulture не видит. Каждая запись объяснена в отчёте.
Файл передаётся vulture вместе с проверяемой папкой:

    vulture src vulture_whitelist.py
    vulture tests vulture_whitelist.py

Файл не импортируется и не исполняется: vulture учитывает только
упоминания имён в нём.
"""

# --- src -------------------------------------------------------------------

# ru.hse.client.Client.Client — публичная точка входа библиотеки.
# В src её никто не создаёт (это верхний уровень), её используют
# потребители библиотеки и тесты (tests/…: Client(...) — 26 вызовов).
# `vulture src` тесты не анализирует, поэтому считает класс неиспользуемым.
Client

# --- tests -----------------------------------------------------------------

# unittest.mock: значения присваиваются атрибутам Mock-объекта
# (mock.login.return_value = ..., mock.withdraw.side_effect = ...).
# Их читает сама библиотека mock при вызове, а не код тестов.
_.return_value
_.side_effect

# pytest-фикстура TestServerClientSystem.server_for_tests
# (@pytest.fixture(autouse=True)): её вызывает pytest, а не код тестов.
_.server_for_tests
