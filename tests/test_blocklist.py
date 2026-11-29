from src.hunter.extract import BLOCKLIST, extract_brainwallet_phrases


def test_hardhat_mnemonic_is_rejected():
    mnemonic = "test test test test test test test test test test test junk"
    abandon_mnemonic = (
        "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon "
        "abandon about"
    )
    assert mnemonic in BLOCKLIST
    assert abandon_mnemonic in BLOCKLIST
    assert list(extract_brainwallet_phrases("mnemonic:\n" + mnemonic)) == []
    assert list(extract_brainwallet_phrases("MNEMONIC:\n" + mnemonic.upper())) == []
    assert list(extract_brainwallet_phrases("recovery phrase\n" + abandon_mnemonic)) == []


def test_normal_mnemonic_passes():
    mnemonic = "legal winner thank year wave sausage worth useful legal winner thank yellow"
    assert list(extract_brainwallet_phrases("recovery phrase\n" + mnemonic)) == [mnemonic]
