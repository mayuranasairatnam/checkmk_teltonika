"""
Validate the documented Teltonika release against the builder.
"""
from pathlib import Path
import re
import runpy


def release_version():
    """
    Read both package versions from the project README.

    Input:
        None.

    Output:
        Mapping of package names to version strings. Raises ValueError for inconsistent metadata.

    """
    root = Path(__file__).resolve().parents[2]
    readme = (root / "README.md").read_text()
    builder = runpy.run_path(str(root / "build_mkp.py"))
    versions = {}
    for key in ("MONITORING", "NOTIFICATION"):
        match = re.search(key.title() + r': \*\*(\d+\.\d+\.\d+)\*\*', readme)
        if not match or match[1] != builder[key + "_VERSION"]:
            raise ValueError(f"{key} README and builder versions must agree")
        versions[builder[key]] = match[1]
    return versions


if __name__ == "__main__":
    for name, version in release_version().items():
        print(f"{name}-{version}.mkp")
