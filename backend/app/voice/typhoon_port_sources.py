"""Generate an isolated Apple compatibility copy of hash-pinned research code.

No generated model code is imported by this module. Original attribution and
the Fairseq license are retained alongside generated files.
"""
import ast
import hashlib
from pathlib import Path


HASHES = {
    "modeling_typhoon2audio.py": "f49168baf4b12764dde2cced81b2f42e6a466f59f3821492d6254fda80ee2e93",
    "configuration_typhoon2audio.py": "d9942056fc58f20bbf75fb1a91dbef1ee5181b65d4f79d70e8829433a65f2a1d",
    "hifigan.py": "e0865dce08f2220ddcc83660ab9c012c1ef90acf7ddc78de0d8c064e44d9bb07",
    "codehifigan.py": "17ec3e59382ebc78c256991bcb00c7c9fbd00b02ab5fa30aa85e379c2fdb0516",
    "fastspeech2.py": "8da3b1004683e02f305aa49e404bf4a1fb4d7f93e68b6aea72d501fe0bcf85c3",
}


def verified_source(root, name):
    path = Path(root) / name
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"Research source hash mismatch: {name}")
    return data.decode("utf-8")


def prepare_sources(snapshot, fairseq, destination):
    """Mechanical, audited compatibility transformations; no network access."""
    model = verified_source(snapshot, "modeling_typhoon2audio.py")
    config = verified_source(snapshot, "configuration_typhoon2audio.py")
    hifi = verified_source(fairseq, "hifigan.py")
    code = verified_source(fairseq, "codehifigan.py")
    fast = verified_source(fairseq, "fastspeech2.py")
    replacements = {
        "from fairseq.models import BaseFairseqModel": "from torch.nn import Module as BaseFairseqModel",
        "from fairseq.models.text_to_speech.codehifigan import CodeGenerator as CodeHiFiGANModel":
            "from .hifigan_units import CodeGenerator as CodeHiFiGANModel",
        '_config._attn_implementation = "flash_attention_2"': '_config._attn_implementation = "sdpa"',
        "        self.vocoder.to(self.device)": "        # Device assignment is deferred until checkpoint tensors are loaded.",
    }
    for before, after in replacements.items():
        if model.count(before) != 1:
            raise ValueError("Unexpected model source structure")
        model = model.replace(before, after)
    tree = ast.parse(fast)
    variance = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "VariancePredictor")

    class DropoutAdapter(ast.NodeTransformer):
        def visit_Call(self, node):
            self.generic_visit(node)
            if isinstance(node.func, ast.Name) and node.func.id == "FairseqDropout":
                node.func = ast.Attribute(value=ast.Name(id="nn", ctx=ast.Load()), attr="Dropout", ctx=ast.Load())
                node.keywords = [item for item in node.keywords if item.arg != "module_name"]
            return node

    variance = ast.unparse(ast.fix_missing_locations(DropoutAdapter().visit(variance)))
    code_tree = ast.parse(code)
    generator = next(node for node in code_tree.body if isinstance(node, ast.ClassDef) and node.name == "CodeGenerator")
    vocoder = "# Derived from Fairseq, MIT license in FAIRSEQ_LICENSE.\nfrom argparse import Namespace\n" + hifi + "\n" + variance + "\n" + ast.get_source_segment(code, generator) + "\n"
    result = {
        "__init__.py": "# Isolated generated research package; not a production voice engine.\n",
        "configuration_typhoon2audio.py": config,
        "modeling_typhoon2audio.py": model,
        "hifigan_units.py": vocoder,
        "FAIRSEQ_LICENSE": (Path(fairseq) / "LICENSE").read_text(),
    }
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name, content in result.items():
        path = root / name
        if path.is_symlink():
            raise ValueError("Generated source must not be a symlink")
        if path.exists() and path.read_text() != content:
            raise ValueError(f"Existing generated source differs: {name}")
        if not path.exists():
            with path.open("x") as stream:
                stream.write(content)
    return root
