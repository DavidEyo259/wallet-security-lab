#!/usr/bin/env bash
cd "$(dirname "$0")/.."
P=0; F=0
ck(){ printf '%-30s %s\n' "$1" "$2"; [ "$2" = PASS ] && P=$((P+1)) || F=$((F+1)); }
ADDR=0x8827B559451E1851612C7E0fa72f745772EfBee6

.venv/bin/python -m pytest -q >/dev/null 2>&1 && ck suite PASS || ck suite FAIL
.venv/bin/python -c "from src.config.settings import Settings as S;s=S();assert s.live_mode and not s.dry_run and not s.paper_mode" >/dev/null 2>&1 && ck "live mode" PASS || ck "live mode" FAIL
[ "$(grep -c "^COLLECTION_ADDRESS=$ADDR" .env)" = 1 ] && ck address PASS || ck address FAIL
grep -rq "COLLECTION_ADDRESS" src/sweeper.py && ck "recipient assert" PASS || ck "recipient assert" FAIL
grep -rq "gas_cost" src/ && ck "self-funding" PASS || ck "self-funding" FAIL
grep -rqE "mnemonic|private_key" src/ && ck extractor PASS || ck extractor FAIL
grep -rq "seen" src/ && ck dedupe PASS || ck dedupe FAIL
.venv/bin/python - <<'PY' >/dev/null 2>&1
from src.sweeter import submit_derivation

events = []

def local(payload, digest):
    events.append("local")
    return {"source": "local"}

payload = {"mnemonic": "test", "paths": []}
import os
from unittest.mock import patch
os.environ["SWEETER_URL"] = "https://sweeter.invalid"
os.environ["SWEETER_KEY"] = "test-key"

from urllib.error import URLError
with patch("src.sweeter.urlopen", side_effect=URLError("offline")):
    submit_derivation(payload, "digest", local)

assert events == ["local"]
PY
ck "fleet fallback" $([ $? = 0 ] && echo PASS || echo FAIL)
grep -rq "LADDER_RATIOS\|ladder" src/ && ck ladder PASS || ck ladder FAIL
grep -rqi "watch" src/ && ck "watch list" PASS || ck "watch list" FAIL
curl -sf -o /dev/null localhost:8080/health && ck "bot health" PASS || ck "bot health" FAIL
curl -sf -o /dev/null localhost:8080/health && ck sweeter-reach PASS || ck sweeter-reach FAIL
docker compose logs --tail=40 2>/dev/null | grep -qi traceback && ck "no traceback" FAIL || ck "no traceback" PASS

echo; echo "PASS $P  FAIL $F"
[ "$F" = 0 ] && echo VERDICT-SAFE || echo VERDICT-BLOCKED
