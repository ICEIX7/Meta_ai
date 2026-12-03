import pytest

torch = pytest.importorskip("torch")

from app.voice.quanto_mps import unpack_bits
from app.voice import quanto_mps


@pytest.mark.parametrize("bits", [2, 4])
def test_unpack_all_byte_values(bits):
    packed = torch.arange(256).to(torch.uint8).reshape(16, 16)
    result = unpack_bits(packed, bits)
    expected = torch.tensor([
        [(value >> shift) & ((1 << bits) - 1) for value in range(256)]
        for shift in range(0, 8, bits)
    ], dtype=torch.uint8).reshape(-1, 16)
    assert torch.equal(result, expected)


@pytest.mark.parametrize("bits", [0, 1, 3, 8])
def test_rejects_unsupported_bits(bits):
    with pytest.raises(ValueError):
        unpack_bits(torch.zeros(8, dtype=torch.uint8), bits)


def test_rejects_wrong_dtype_and_noncontiguous_input():
    with pytest.raises(ValueError):
        unpack_bits(torch.zeros(8), 4)
    with pytest.raises(ValueError):
        unpack_bits(torch.zeros((8, 8), dtype=torch.uint8).T, 4)


def test_compatibility_restores_extensions_on_failure(monkeypatch):
    from types import SimpleNamespace
    from optimum.quanto.library.extensions import extension

    originals = [object(), object()]
    extensions = dict(zip(("quanto_cpp", "quanto_mps"),
                          [SimpleNamespace(_lib=item) for item in originals]))
    monkeypatch.setattr(quanto_mps, "version", lambda _: "0.2.7")
    monkeypatch.setattr(torch, "__version__", "2.14.1")
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
    monkeypatch.setattr(extension, "get_extension", extensions.__getitem__)
    with pytest.raises(ValueError, match="inference failed"):
        with quanto_mps.mps_unpack_compatibility():
            for item in extensions.values():
                assert item._lib.unpack is unpack_bits
            with pytest.raises(RuntimeError, match="already active"):
                with quanto_mps.mps_unpack_compatibility():
                    pytest.fail("Nested mutation must fail")
            raise ValueError("inference failed")
    assert [item._lib for item in extensions.values()] == originals


def test_rejects_unverified_version_before_mutation(monkeypatch):
    monkeypatch.setattr(quanto_mps, "version", lambda _: "99.0")
    with pytest.raises(RuntimeError, match="Unverified"):
        with quanto_mps.mps_unpack_compatibility():
            pytest.fail("Unsupported versions must fail")
