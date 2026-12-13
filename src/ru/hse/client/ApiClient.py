import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse

# Таймаут HTTP-запроса к серверу, секунды: (установка соединения, чтение ответа).
# Без него requests ждёт ответа бесконечно, и клиент зависает вместе с сервером.
REQUEST_TIMEOUT = (5, 30)


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url):
        self.connection_uri = url

    def _post(self, path: str, payload: dict) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}{path}",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except (requests.ConnectionError, requests.Timeout) as e:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(e))
        except Exception as e:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(e))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/withdraw",
            {"login": login, "session": session, "amount": balance},
        )

    def deposit(self, login, session, balance):
        return self._post(
            "/account/deposit",
            {"login": login, "session": session, "amount": balance},
        )

    def get_balance(self, login, session):
        return self._post("/account/balance", {"login": login, "session": session})

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", {"login": login, "password": password})

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", {"login": login, "password": password})

    def logout(self, login, active_session):
        return self._post(
            "/account/logout", {"login": login, "session": active_session}
        )
