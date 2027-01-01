from init_repo import hello


def test_hello() -> None:
    assert hello() == "Hello from init-repo!"
