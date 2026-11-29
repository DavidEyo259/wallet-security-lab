import os
import unittest
from unittest.mock import patch
from urllib.error import URLError

from src.sweeter import submit_derivation


class SubmitDerivationTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"mnemonic": "test", "paths": []}
        self.expected_digest = "digest"
        self.local_derivation = lambda payload, digest: {
            "source": "local",
            "payload": payload,
            "expected_digest": digest,
        }

    def test_falls_back_when_post_has_connection_error(self):
        with patch.dict(os.environ, {"SWEETER_URL": "https://sweeter.invalid", "SWEETER_KEY": "key"}):
            with patch("src.sweeter.urlopen", side_effect=URLError("connection failed")):
                result = submit_derivation(
                    self.payload, self.expected_digest, self.local_derivation
                )

        self.assertEqual(result["source"], "local")
        self.assertEqual(result["payload"], self.payload)
        self.assertEqual(result["expected_digest"], self.expected_digest)

    def test_falls_back_when_environment_is_empty(self):
        with patch.dict(os.environ, {"SWEETER_URL": "", "SWEETER_KEY": ""}):
            with patch("src.sweeter.urlopen") as post:
                result = submit_derivation(
                    self.payload, self.expected_digest, self.local_derivation
                )

        post.assert_not_called()
        self.assertEqual(result["source"], "local")


if __name__ == "__main__":
    unittest.main()
