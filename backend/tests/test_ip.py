from app.core.ip import is_ip_allowed


def test_ip_allowlist():
    assert is_ip_allowed("127.0.0.1", ["127.0.0.1"]) is True
    assert is_ip_allowed("::1", ["127.0.0.1", "::1"]) is True
    assert is_ip_allowed("192.168.1.20", ["192.168.1.0/24"]) is True
    assert is_ip_allowed("192.168.2.20", ["192.168.1.0/24"]) is False
    assert is_ip_allowed("10.0.0.2", ["*"]) is True
    assert is_ip_allowed("not-an-ip", ["127.0.0.1"]) is False
