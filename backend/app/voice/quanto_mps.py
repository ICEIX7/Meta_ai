"""Process-local compatibility bridge for the isolated Thai audio experiment.

This is not a model loader or a production voice engine. Quanto 0.2.7's
compiled MPS unpack extension does not build with this experiment's PyTorch.
Use equivalent tensor operations without compiling third-party source.
"""
from contextlib import contextmanager
from importlib.metadata import version
from threading import Lock
from types import SimpleNamespace


_lock = Lock()


def unpack_bits(packed, bits):
    import torch

    if bits not in (2, 4):
        raise ValueError("Only two-bit and four-bit weights are supported")
    if packed.dtype != torch.uint8 or not packed.is_contiguous() or packed.ndim < 1:
        raise ValueError("Expected a contiguous uint8 packed tensor")
    if packed.device.type not in {"cpu", "mps"}:
        raise ValueError("Only CPU and MPS tensors are supported")
    # Quanto packs successive groups along dimension zero, not interleaved.
    values = []
    for shift in range(0, 8, bits):
        masked = torch.bitwise_and(packed, (1 << (shift + bits)) - 1)
        values.append(torch.div(masked, 1 << shift, rounding_mode="floor"))
    return torch.cat(values, dim=0).to(torch.uint8)


@contextmanager
def mps_unpack_compatibility():
    """Scope the private-API workaround to one serial experiment process.

    Keep this context alive through quantized inference. Never invoke from the
    production backend: it modifies Quanto's process-global extension object.
    """
    import torch

    if version("optimum-quanto") != "0.2.7" or torch.__version__.split("+")[0] not in {"2.11.0", "2.14.1"}:
        raise RuntimeError("Unverified Quanto/PyTorch combination; compatibility bridge disabled")
    if not torch.backends.mps.is_available():
        raise RuntimeError("Apple MPS is required")
    if not _lock.acquire(blocking=False):
        raise RuntimeError("An MPS compatibility experiment is already active")
    try:
        from optimum.quanto.library.extensions.extension import get_extension

        extensions = [get_extension(name) for name in ("quanto_cpp", "quanto_mps")]
        originals = [extension._lib for extension in extensions]
        for extension in extensions:
            extension._lib = SimpleNamespace(unpack=unpack_bits)
        try:
            yield
        finally:
            for extension, original in zip(extensions, originals):
                extension._lib = original
    finally:
        _lock.release()
