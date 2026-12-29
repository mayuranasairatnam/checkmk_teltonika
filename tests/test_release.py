"""
Offline tests for release selection and reproducible MKP builds.

Input:
    The package builder, release script and documented versions.

Output:
    Offline tests for release selection and versioned builds.
"""
import argparse
import ast
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    """
    Load a build or release script without running its command-line entry point.

    Input:
        name: Module name used for the test import.
        path: Local Python source path.

    Output:
        Loaded module.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load_module('release_builder', ROOT / 'build_mkp.py')
release = load_module('release_version', ROOT / '.github/scripts/release_version.py')


class ReleaseTests(unittest.TestCase):
    """
    Verify release version selection and reproducible MKP contents.

    Input:
        The test method selected by the unittest runner.

    Output:
        A ReleaseTests instance for the selected test.
    """

    def test_version_selection(self):
        """
        Verify that each package uses its version documented in the README.

        Input:
            None.

        Output:
            None. Checks the actual version and rejects missing or inconsistent metadata.

        """
        self.assertEqual(release.release_version(), {
            builder.MONITORING: builder.MONITORING_VERSION,
            builder.NOTIFICATION: builder.NOTIFICATION_VERSION,
        })
        for text in ('', 'Version: **1.0**', f'Monitoring: **{builder.MONITORING_VERSION}** · Notification: **0.0.0**'):
            with self.subTest(text=text), patch.object(Path, 'read_text', return_value=text):
                with self.assertRaises(ValueError):
                    release.release_version()

    def test_release_version_matches_filename_and_metadata(self):
        """
        Build twice with independent release versions and compare both manifests.

        Input:
            None.

        Output:
            None. Checks filenames, metadata and reproducibility for both packages.

        """
        expected = json.loads(Path(__file__).with_name('expected_package.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('cmk_addons_plugins', 'plugins', 'LICENSE'):
                source = ROOT / name
                if source.exists():
                    (root / name).symlink_to(source, target_is_directory=source.is_dir())
            with patch.object(builder, 'ROOT', root), redirect_stdout(io.StringIO()):
                paths = builder.build('1.2.3', '2.0.0')
                self.assertEqual(len(paths), len(expected))
                first = [path.read_bytes() for path in paths]
                for path, spec, version in zip(paths, expected, ('1.2.3', '2.0.0')):
                    self.assertEqual(path.name, f"{spec['name']}-{version}.mkp")
                    with tarfile.open(path) as archive:
                        metadata = json.load(archive.extractfile('info.json'))
                        self.assertEqual(ast.literal_eval(archive.extractfile('info').read().decode()), metadata)
                    self.assertEqual(metadata['version'], version)
                    self.assertEqual(metadata['name'], spec['name'])
                    self.assertEqual(metadata['author'], 'Mayuran Asairatnam')
                self.assertEqual([p.read_bytes() for p in builder.build('1.2.3', '2.0.0')], first)

    def test_invalid_versions_are_rejected(self):
        """
        Reject malformed versions, prereleases and relative paths.

        Input:
            Malformed version strings, prereleases and a relative path.

        Output:
            Each invalid version raises argparse.ArgumentTypeError.
        """
        for version in ('v1.0.0', '01.0.0', '1.0', '../other', '1.0.0-rc1'):
            with self.subTest(version=version):
                with self.assertRaises(argparse.ArgumentTypeError):
                    builder.build(version)


if __name__ == '__main__':
    unittest.main()
