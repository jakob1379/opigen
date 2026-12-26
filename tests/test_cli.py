from __future__ import annotations

from pathlib import Path

import pytest

from backup.cli import main
from backup.docker_client import Mount, WorkerResult
from backup.state import StateStore
from tests.fakes import FakeContainer, FakeDockerClient


@pytest.fixture
def docker_client(monkeypatch) -> FakeDockerClient:
    client = FakeDockerClient(
        [
            FakeContainer(
                "db",
                labels={"backup.enabled": "true", "backup.group": "db"},
                mounts=[Mount(type="volume", name="db-data", destination="/data")],
            )
        ]
    )
    monkeypatch.setattr("backup.cli.DockerClient", lambda: client)
    return client


@pytest.fixture
def config_path(tmp_path: Path, secret_files: dict[str, Path]) -> Path:
    path = tmp_path / "backup.toml"
    path.write_text(
        f"""
[backup]
repository = "s3:http://example/backups"
password_file = "{secret_files["password"]}"

[health]
port = 0

[schedule]
enabled = false

[state]
path = "{tmp_path / "state.json"}"
""".strip(),
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("command", ["run-once", "serve"])
@pytest.mark.parametrize("exit_code", [0, 1])
def test_backup_exit_code(docker_client, config_path, command, exit_code):
    docker_client.results = [
        WorkerResult(0, "snapshots"),
        WorkerResult(exit_code, "backup"),
    ]

    assert main([command, "--config", str(config_path)]) == exit_code


@pytest.mark.parametrize("exit_code", [0, 1])
def test_restore_volume_exit_code(docker_client, config_path, tmp_path, exit_code):
    docker_client.results = [
        WorkerResult(0, "snapshots"),
        WorkerResult(0, "snapshot abc123 saved"),
    ]
    assert main(["run-once", "--config", str(config_path)]) == 0
    [record] = StateStore(tmp_path / "state.json").load().backups
    docker_client.results = [
        WorkerResult(0, "snapshots"),
        WorkerResult(exit_code, "restore"),
    ]

    assert main(["restore", "volume", record.id, "--config", str(config_path)]) == exit_code


@pytest.mark.parametrize("command", ["plan", "volume"])
@pytest.mark.usefixtures("docker_client")
def test_restore_unknown_backup_exits_1(config_path, command):
    assert main(["restore", command, "missing", "--config", str(config_path)]) == 1
