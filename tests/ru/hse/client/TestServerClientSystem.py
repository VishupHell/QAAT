import os
import shutil
import socket
import tempfile
import time
import uuid
from pathlib import Path

import pytest
import requests

# Тесту нужен subprocess, чтобы запустить локальный Java-сервер (см. фикстуру).
from subprocess import PIPE, STDOUT, Popen, TimeoutExpired  # nosec B404

from ru.hse.client.Client import Client


def _free_port() -> int:
    # Свободный порт выдаёт ОС: фиксированный 7000 может быть занят
    # (на macOS его держит AirPlay Receiver).
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_server(url: str, process: Popen, log, timeout_s: float = 20.0) -> None:
    # Ждём ответа именно нашего сервера, а не просто открытого порта:
    # корневой маршрут сервера отвечает "Server is online. ...".
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if process.poll() is not None:
            log.seek(0)
            raise RuntimeError(
                f"Server exited with code {process.returncode}:\n{log.read()}"
            )
        try:
            text = requests.get(url, timeout=1).text
        except requests.RequestException:
            text = ""
        if "Server is online" in text:
            return
        time.sleep(0.2)
    raise RuntimeError(f"Server did not answer on {url} within {timeout_s}s")


class TestServerClientSystem:
    @pytest.fixture(scope="class", autouse=True)
    def server_for_tests(self, request):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            request.cls.server_url = server_url
            yield "external-server"
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"

        java = shutil.which("java")
        if java is None:
            raise RuntimeError(
                "java not found in PATH: it is required to run the server"
            )

        # Аргументы фиксированы (абсолютный путь к java и имя jar из репозитория),
        # shell не используется, внешний ввод в команду не попадает.
        port = _free_port()
        log = tempfile.TemporaryFile(mode="w+")
        process = Popen(  # nosec B603
            [java, "-jar", jar_path.name, str(port)],
            cwd=str(server_dir),
            stdin=PIPE,
            stdout=log,
            stderr=STDOUT,
            text=True,
        )

        request.cls.server_url = f"http://127.0.0.1:{port}"
        _wait_server(request.cls.server_url, process, log)

        yield "local-server"

        try:
            if process.stdin:
                process.stdin.write("stop\n")
                process.stdin.flush()
        except OSError:
            # Сервер уже завершился и закрыл stdin: останавливать нечего.
            pass

        try:
            process.wait(timeout=5)
        except TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=3)
            except TimeoutExpired:
                process.kill()
                process.wait()
        log.close()

    def setup_method(self):
        self.client = Client(self.server_url, None)

    def test_client_register_success(self):
        # arrange
        login = f"loginRegisterCorrect_{uuid.uuid4().hex[:16]}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        login = f"loginCorrectForRelogin_{uuid.uuid4().hex[:16]}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)
