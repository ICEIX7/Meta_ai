"""Install the pinned public MIT ONNX conversion; never uploads audio."""
import hashlib
from pathlib import Path
import tempfile
import urllib.request

REVISION = "733a93b6473d019a773298e08cefa686894b1854"
SHA256 = "057ee564753071c0b09b5b611648b50ac188d50846bff5f01e9f7bbf1591ea25"
URL = f"https://huggingface.co/onnx-community/pyannote-segmentation-3.0/resolve/{REVISION}/onnx/model.onnx"


def main():
    target = Path(__file__).resolve().parents[1] / "backend/data/models/pyannote-segmentation-3.0.onnx"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with urllib.request.urlopen(URL, timeout=60) as response, tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
            temporary = Path(output.name)
            size = 0
            while chunk := response.read(65536):
                size += len(chunk)
                if size > 10_000_000:
                    raise ValueError("Unexpected model size")
                output.write(chunk)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != SHA256:
            raise ValueError("Model checksum mismatch")
        temporary.replace(target)
        print(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
