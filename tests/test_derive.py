import subprocess
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "derive.py"
MNEMONIC = "test test test test test test test test test test test junk"


class DeriveTests(unittest.TestCase):
    def derive(self, mnemonic=MNEMONIC):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=mnemonic + "\n",
            text=True,
            capture_output=True,
            check=True,
        )
        return [line.split() for line in result.stdout.splitlines()]

    def test_derives_expected_addresses_and_paths(self):
        rows = self.derive()
        self.assertEqual(len(rows), 8)

        evm = rows[:5]
        btc = rows[5:]
        for index, row in enumerate(evm):
            self.assertEqual(row, [str(index), f"m/44'/60'/0'/0/{index}", row[2]])
            self.assertRegex(row[2], r"^0x[0-9a-fA-F]{40}$")
        self.assertEqual(evm[0][2], "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266")

        # EVM account indices belong to one derivation space, not separate roots.
        self.assertEqual(len({row[2].lower() for row in evm}), len(evm))

        for index, row in enumerate(btc):
            self.assertEqual(row, [str(index), f"m/84'/0'/0'/0/{index}", row[2]])
            self.assertRegex(row[2], r"^bc1[0-9a-z]+$")

    def test_accepts_24_word_mnemonic(self):
        mnemonic = " ".join(["abandon"] * 23 + ["art"])
        self.assertEqual(len(self.derive(mnemonic)), 8)


if __name__ == "__main__":
    unittest.main()
