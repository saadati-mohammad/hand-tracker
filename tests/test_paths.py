"""Tests for source-tree and installed MediaPipe asset discovery."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hand_tracker import paths


class AssetPathTests(unittest.TestCase):
    def test_repository_asset_is_found_from_source_checkout(self):
        model = paths.asset("hand_landmarker.task")
        self.assertTrue(model.is_file())
        self.assertEqual(paths.asset_dir(), model.parent)

    def test_installed_share_directory_is_discovered(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prefix = root / "prefix"
            module = root / "site-packages" / "hand_tracker" / "paths.py"
            assets = prefix / "share" / "air-violin-studio" / "assets"
            assets.mkdir(parents=True)
            (assets / "hand_landmarker.task").write_bytes(b"test model")
            with (
                mock.patch.object(paths, "__file__", str(module)),
                mock.patch.object(paths.sys, "prefix", str(prefix)),
            ):
                self.assertEqual(paths.asset_dir(), assets)
                self.assertEqual(paths.asset("hand_landmarker.task"), assets / "hand_landmarker.task")


if __name__ == "__main__":
    unittest.main(verbosity=2)
