from shop import fee, host


def test_fee():
    assert fee(100) in (0, 5)
    assert fee(20) == 5


def test_host():
    assert host("example.com") == "example.com"
