import json
from unittest.mock import patch

import src.scouts.grepapp as g

def test_parse_hits_snippets():
    payload = {"hits": [{"snippet": "0x" + "a"*64}, {"content": "hello world"}]}
    with patch.object(g, "_fetch_json", return_value=payload):
        out = g.fetch_candidates("q", seen=set())
    assert len(out) == 1
