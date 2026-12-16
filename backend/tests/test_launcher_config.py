"""Full-stack launches must ignore obsolete local storage/relay settings."""

# Kiểm tra cấu hình kết nối mà trình khởi động truyền khi bật toàn bộ dịch vụ.
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url

from app.core import config


# Bài kiểm thử yêu cầu result.minio_secret_key bằng 'custom-secret'.
@pytest.mark.parametrize("platform", ["nt", "posix"])
@pytest.mark.parametrize("wsl_ip", [None, "172.28.64.10"])
def test_full_stack_connection_settings(monkeypatch, platform, wsl_ip):
    configured = config.Settings(
        _env_file=None,
        storage_backend="local",
        mysql_host="127.0.0.1",
        mysql_port=13307,
        database_url="mysql+pymysql://user:p%40ss@127.0.0.1:13307/lakehouse",
        minio_endpoint="127.0.0.1:19000",
        minio_access_key="custom-access",
        minio_secret_key="custom-secret",
    )
    # Python xét wsl_ip rồi chỉ tính nhánh được chọn để gán cho environment.
    environment = {"STOCK_LH_WSL_IP": wsl_ip} if wsl_ip else {}
    # Replace this module's os reference, not the global os.name: pytest and
    # pathlib must keep using the real host platform.
    monkeypatch.setattr(config, "os", SimpleNamespace(name=platform, environ=environment))
    monkeypatch.setattr(config, "Settings", lambda: configured)

    result = config.get_settings.__wrapped__()
    url = make_url(result.database_url)
    if platform == "nt" and wsl_ip:
        assert result.storage_backend == "minio"
        assert result.mysql_host == url.host == wsl_ip
        assert result.mysql_port == url.port == 3307
        assert result.minio_endpoint == f"{wsl_ip}:9000"
    else:
        assert result.storage_backend == "local"
        assert result.mysql_host == url.host == "127.0.0.1"
        assert result.mysql_port == url.port == 13307
        assert result.minio_endpoint == "127.0.0.1:19000"
    assert url.username == "user"
    assert url.password == "p@ss"
    assert url.database == "lakehouse"
    assert result.minio_access_key == "custom-access"
    assert result.minio_secret_key == "custom-secret"
