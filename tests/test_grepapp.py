import http.client

from src.scouts.grepapp import _fetch_json, build_search_url


class FakeResponse:
    status = 200

    def read(self):
        return b"{}"


class FakeConnection:
    def request(self, method, path, body=None, headers=None):
        self.request_headers = headers

    def getresponse(self):
        return FakeResponse()

    def close(self):
        pass


def test_grepapp_search_url_encodes_query():
    assert build_search_url("wallet key") == (
        "https://grep.app/api/search?q=wallet+key"
    )


def test_grepapp_request_user_agent(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(http.client, "HTTPSConnection", lambda *args, **kwargs: connection)

    assert _fetch_json("https://grep.app/api/search?q=wallet") == {}
    assert connection.request_headers["User-Agent"] == "wallet-lab/1.0"
