from src.hunter.extract import BLOCKLIST, extract_brainwallet_phrases


def test_hardhat_mnemonic_is_rejected():
    mnemonic = "test test test test test test test test test test test junk"
    assert mnemonic in BLOCKLIST
    assert (
        "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
        in BLOCKLIST
    )
    assert list(extract_brainwallet_phrases("mnemonic:\n" + mnemonic)) == []


def test_normal_mnemonic_passes():
    mnemonic = "legal winner thank year wave sausage worth useful legal winner thank yellow"
    assert list(extract_brainwallet_phrases("recovery phrase\n" + mnemonic)) == [mnemonic]
