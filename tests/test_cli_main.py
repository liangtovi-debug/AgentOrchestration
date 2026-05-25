from src.cli import main


def test_deploy_handler_returns_nonzero_on_backend_failure(monkeypatch, capsys):
    def fake_deploy(_manifest):
        raise RuntimeError("network unavailable")

    monkeypatch.setattr(main, "deploy_agent", fake_deploy)

    code = main.cli(["deploy", "agent.yaml"])

    assert code == 1
    captured = capsys.readouterr()
    assert "Deploy failed: network unavailable" in captured.err


def test_deploy_handler_returns_zero_on_success(monkeypatch):
    monkeypatch.setattr(main, "deploy_agent", lambda _manifest: 0)

    code = main.cli(["deploy", "agent.yaml"])

    assert code == 0

