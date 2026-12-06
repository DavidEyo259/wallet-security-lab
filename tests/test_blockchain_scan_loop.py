import src.blockchain_scan_loop as scanner


def test_scan_loop_runs_scan_at_configured_interval(monkeypatch):
    scans = []
    sleeps = []

    def scan(chain_access, addresses):
        scans.append((chain_access, addresses))
        return [{"balance": 0}, {"balance": None}]

    def sleep(interval):
        sleeps.append(interval)
        scanner._RUNNING = False

    monkeypatch.setattr(scanner, "_RUNNING", True)
    monkeypatch.setattr(scanner, "run_blockchain_scan", scan)
    monkeypatch.setattr(scanner.time, "sleep", sleep)

    chain_access = object()
    scanner.run_scan_loop(chain_access)

    assert len(scans) == 1
    assert scans[0][0] is chain_access
    assert sleeps == [scanner.settings.scan_interval_seconds]
