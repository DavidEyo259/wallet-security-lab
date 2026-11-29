import unittest

from src.sweeter import _canonical_payload


class FleetContractTests(unittest.TestCase):
    def test_exact_key_set(self):
        payload = {"mnemonic": "abandon abandon", "paths": ["m/44'/60'/0'/0/0"]}
        self.assertEqual(set(_canonical_payload(payload)), {"mnemonic", "paths"})

    def test_extra_key_rejected(self):
        with self.assertRaises(ValueError):
            _canonical_payload({"mnemonic": "x", "paths": [], "secret": "y"})

    def test_missing_key_rejected(self):
        with self.assertRaises(ValueError):
            _canonical_payload({"mnemonic": "x"})


if __name__ == "__main__":
    unittest.main()
