import pytest

from fusion2solidcraft.bundle import BundleRefused, load_bundle
from bundle_members import good_members, write_bundle, write_raw_zip


MIB = 1024 * 1024


def test_load_refuses_member_over_32_mib(tmp_path):
    members = {"export.step": b"\0" * (32 * MIB + 1)}
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_refuses_too_many_members(tmp_path):
    members = {"m/%d.bin" % i: b"x" for i in range(4096)}
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_refuses_expanded_size_over_256_mib(tmp_path):
    members = {"m/%d.bin" % i: b"\0" * (29 * MIB) for i in range(9)}
    assert sum(map(len, members.values())) > 256 * MIB
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_accepts_the_limits(tmp_path):
    members = good_members()
    members["big.bin"] = b"\0" * (32 * MIB)
    assert load_bundle(write_bundle(tmp_path / "a.fusion-bundle", members)).design_id == "d1"
