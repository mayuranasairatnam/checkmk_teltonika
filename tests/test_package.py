"""
Verify both default MKPs produced by the same command used in CI.

Input:
    The project sources, license and expected package manifest.

Output:
    Offline tests for archive contents, permissions and reproducibility.
"""
import ast
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    """
    Check the package manifest against the installed files.

    Input:
        The test method selected by the unittest runner.

    Output:
        A PackageTests instance for the selected test.
    """

    def test_package_contents(self):
        """
        Build both MKPs twice in an isolated directory.

        Input:
            None.

        Output:
            None. Checks reproducibility, independent installation paths and both archives.

        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copyfile(ROOT / 'build_mkp.py', root / 'build_mkp.py')
            expected = json.loads(Path(__file__).with_name('expected_package.json').read_text())
            builder = runpy.run_path(str(ROOT / 'build_mkp.py'))
            versions = {builder[k]: builder[k + '_VERSION'] for k in ('MONITORING', 'NOTIFICATION')}
            for name in ('cmk_addons_plugins', 'plugins', 'LICENSE'):
                source = ROOT / name
                if source.exists():
                    (root / name).symlink_to(source, target_is_directory=source.is_dir())
            command = [sys.executable, '-B', 'build_mkp.py']
            subprocess.run(command, cwd=root, check=True, stdout=subprocess.PIPE)
            first = {path.name: path.read_bytes() for path in root.glob('*.mkp')}
            self.assertCountEqual(first, [f"{name}-{v}.mkp" for name, v in versions.items()])
            subprocess.run(command, cwd=root, check=True, stdout=subprocess.PIPE)
            installed = set()
            for spec in expected:
                version = versions[spec["name"]]
                package = root / f"{spec['name']}-{version}.mkp"
                self.assertEqual(first[package.name], package.read_bytes())
                self.verify_package(package, spec, version)
                for group, names in spec['files'].items():
                    for name in names:
                        self.assertNotIn((group, name), installed)
                        installed.add((group, name))

    def verify_package(self, package, expected, version):
        """
        Inspect a single MKP against its independent manifest.

        Input:
            package: Archive path.
            expected: Expected metadata, files and executable paths.
            version: Expected package version.

        Output:
            None. Checks metadata, file contents, license and permissions.

        """
        executables = expected['executables']
        files = expected['files']
        license_path = expected['name'] + '/LICENSE'
        self.assertIn(license_path, files['cmk_addons_plugins'])
        license_text = (ROOT / 'LICENSE').read_text()
        self.assertIn('GNU GENERAL PUBLIC LICENSE', license_text)
        self.assertIn('Version 2, June 1991', license_text)
        self.assertIn('[GPL-2.0-or-later](LICENSE)', (ROOT / 'README.md').read_text())
        self.assertTrue(all(any(executable in names for names in files.values()) for executable in executables))
        with tarfile.open(package) as archive:
            info = json.load(archive.extractfile('info.json'))
            self.assertEqual(ast.literal_eval(archive.extractfile('info').read().decode()), info)
            self.assertEqual(info['name'], expected['name'])
            self.assertEqual(info['title'], expected['title'])
            self.assertEqual(info['author'], 'Mayuran Asairatnam')
            self.assertEqual(info['version'], version)
            self.assertEqual(info['version.min_required'], '2.4.0')
            self.assertEqual(info['version.packaged'], '2.4.0')
            self.assertEqual(info['version.usable_until'], '2.5.99')
            self.assertEqual(info['files'], files)
            self.assertEqual(info['num_files'], sum(map(len, files.values())))
            self.assertCountEqual(archive.getnames(), ['info', 'info.json', *[f'{k}.tar' for k in files]])
            for group, names in files.items():
                source = ROOT / ('plugins' if group == 'notifications' else group)
                with tarfile.open(fileobj=archive.extractfile(f'{group}.tar')) as inner:
                    self.assertEqual(inner.getnames(), names)
                    for name in names:
                        path = ROOT / 'LICENSE' if name.endswith('/LICENSE') else source / name
                        self.assertEqual(inner.extractfile(name).read(), path.read_bytes())
                        self.assertEqual(inner.getmember(name).mode, 0o755 if name in executables else 0o644)


if __name__ == '__main__':
    unittest.main()
