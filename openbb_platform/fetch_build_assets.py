"""Copy the generated provider catalogs from the wheels published on PyPI.

Some providers have a ``hatch_build.py`` hook that crawls a public API (EIA, BLS,
OECD, ...) when its catalog is missing. That is slow, depends on every API being
reachable, and for EIA requires an API key. Each hook reuses an existing catalog,
so running this before ``dev_install.py`` skips the crawls.
"""

import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

PROVIDERS_PATH = Path(__file__).parent.resolve() / "providers"
CATALOG_SUFFIXES = (".xz", ".gz", ".zip")


def log(message: str) -> None:
    """Write a progress line to stdout immediately.

    Parameters
    ----------
    message : str
        The line to write.
    """
    sys.stdout.write(f"[fetch_build_assets] {message}\n")
    sys.stdout.flush()


def fetch_assets(package: Path) -> None:
    """Add the catalogs missing from a provider, taken from its published wheel.

    The wheel must have the version declared in the provider's pyproject.toml. When it
    isn't published, the provider is left as it is and its build hook generates the catalog.

    Parameters
    ----------
    package : Path
        The provider directory.
    """
    pyproject = tomllib.loads((package / "pyproject.toml").read_text(encoding="utf-8"))
    requirement = f"{pyproject['project']['name']}=={pyproject['project']['version']}"
    with tempfile.TemporaryDirectory() as directory:
        command = [sys.executable, "-m", "pip", "download", "--quiet", "--no-deps"]
        command += ["--only-binary", ":all:", "--dest", directory, requirement]
        if subprocess.run(command, check=False).returncode != 0:  # noqa: S603
            log(f"{requirement}: no published wheel, skipping")
            return
        with zipfile.ZipFile(next(Path(directory).glob("*.whl"))) as wheel:
            for name in wheel.namelist():
                if "/assets/" not in name or not name.endswith(CATALOG_SUFFIXES):
                    continue
                if not (package / name).exists():
                    wheel.extract(name, package)
                    log(f"{requirement}: {name}")


if __name__ == "__main__":
    for hook in sorted(PROVIDERS_PATH.glob("*/hatch_build.py")):
        fetch_assets(hook.parent)
