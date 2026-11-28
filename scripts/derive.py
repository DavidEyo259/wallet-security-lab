#!/usr/bin/env python3
"""Derive sample EVM and native SegWit addresses from a BIP39 mnemonic."""

import hashlib
import sys

from Crypto.Hash import RIPEMD160
from eth_account import Account
from eth_keys import keys


BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def convert_bits(data: bytes, from_bits: int, to_bits: int) -> list[int]:
    accumulator = 0
    bit_count = 0
    result = []
    mask = (1 << to_bits) - 1
    for value in data:
        accumulator = (accumulator << from_bits) | value
        bit_count += from_bits
        while bit_count >= to_bits:
            bit_count -= to_bits
            result.append((accumulator >> bit_count) & mask)
    if bit_count:
        result.append((accumulator << (to_bits - bit_count)) & mask)
    return result


def bech32_polymod(values: list[int]) -> int:
    generators = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    checksum = 1
    for value in values:
        top = checksum >> 25
        checksum = ((checksum & 0x1FFFFFF) << 5) ^ value
        for bit, generator in enumerate(generators):
            if (top >> bit) & 1:
                checksum ^= generator
    return checksum


def segwit_address(public_key: bytes) -> str:
    witness_program = RIPEMD160.new(hashlib.sha256(public_key).digest()).digest()
    data = [0, *convert_bits(witness_program, 8, 5)]
    hrp = "bc"
    expanded_hrp = [ord(char) >> 5 for char in hrp] + [0]
    expanded_hrp += [ord(char) & 31 for char in hrp]
    polymod_input = expanded_hrp + data + [0] * 6
    checksum = bech32_polymod(polymod_input) ^ 1
    checksum_values = [(checksum >> (5 * (5 - index))) & 31 for index in range(6)]
    return hrp + "1" + "".join(
        BECH32_CHARSET[value] for value in data + checksum_values
    )


def main() -> int:
    mnemonic = sys.stdin.read().strip()
    word_count = len(mnemonic.split())
    if word_count not in (12, 24):
        print("Expected a 12- or 24-word BIP39 mnemonic on stdin.", file=sys.stderr)
        return 2

    Account.enable_unaudited_hdwallet_features()
    for index in range(5):
        path = f"m/44'/60'/0'/0/{index}"
        account = Account.from_mnemonic(mnemonic, account_path=path)
        print(index, path, account.address)

    for index in range(3):
        path = f"m/84'/0'/0'/0/{index}"
        account = Account.from_mnemonic(mnemonic, account_path=path)
        public_key = keys.PrivateKey(account.key).public_key.to_compressed_bytes()
        print(index, path, segwit_address(public_key))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
