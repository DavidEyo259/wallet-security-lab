import json

import src.main as main_module


def test_main_boot_logs_dry_run_state(capsys, monkeypatch):
    monkeypatch.setattr(main_module, "run_poll_loop", lambda conn, chain_access: None)
    monkeypatch.setattr(main_module.settings, "dry_run", True)

    main_module.main()

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    messages = [record["message"] for record in lines]
    assert "wallet security lab starting" in messages
    assert any("dry run is enabled" in message for message in messages)
    boot = [record for record in lines if record["message"] == "wallet security lab starting"][0]
    assert boot["live_mode"] is True
    assert boot["dry_run"] is True
    assert boot["app_env"] == "development"
