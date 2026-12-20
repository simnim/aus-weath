from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from serve import PAGE


@pytest.mark.parametrize("path", ["", "index.html", "?x=1"])
def test_serves_the_page(base_url, path):
    with urlopen(base_url + path) as response:
        assert response.read() == PAGE.read_bytes()
        assert response.headers["Content-Type"].startswith("text/html")


@pytest.mark.parametrize("path", ["README.md", "serve.py", ".git/config", "../README.md", "tests/"])
def test_serves_nothing_else(base_url, path):
    with pytest.raises(HTTPError) as error:
        urlopen(base_url + path)
    assert error.value.code == 404
