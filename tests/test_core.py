"""Unit tests for pure core helpers (no printer hardware needed).

Run:  PYTHONPATH=src python -m unittest discover -s tests -v
"""

import tempfile
import unittest
from pathlib import Path

from printhub.core.cups import (
    _clean_queue_name,
    _display_name_from_uri,
    build_print_files,
)
from printhub.core.scanner import SCAN_MODES


class TestQueueNames(unittest.TestCase):
    def test_spaces_become_dashes(self):
        self.assertEqual(_clean_queue_name("Canon G3060 series"), "Canon-G3060-series")

    def test_empty_falls_back(self):
        self.assertEqual(_clean_queue_name("!!!"), "Printer")


class TestDiscoveryNames(unittest.TestCase):
    def test_ipp_name(self):
        uri = "ipp://Canon%20G3060%20series._ipp._tcp.local/"
        self.assertEqual(_display_name_from_uri(uri), "Canon G3060 series")

    def test_ipps_name(self):
        uri = "ipps://Canon%20G3060%20series._ipps._tcp.local/"
        self.assertEqual(_display_name_from_uri(uri), "Canon G3060 series")


class TestBuildPrintFiles(unittest.TestCase):
    def test_reverse_order(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as a:
            a.write(b"a")
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as b:
            b.write(b"b")
        try:
            files, tmp = build_print_files([a.name, b.name],
                                           render_pdfs=False, reverse_order=True)
            self.assertEqual(files, [b.name, a.name])
            self.assertIsNone(tmp)
            files2, _ = build_print_files([a.name, b.name],
                                          render_pdfs=False, reverse_order=False)
            self.assertEqual(files2, [a.name, b.name])
        finally:
            Path(a.name).unlink(missing_ok=True)
            Path(b.name).unlink(missing_ok=True)


class TestScannerModes(unittest.TestCase):
    def test_modes_map_to_sane_names(self):
        self.assertEqual(SCAN_MODES["Color"], "Color")
        self.assertEqual(SCAN_MODES["Grayscale"], "Gray")
        self.assertEqual(SCAN_MODES["Black & white"], "Lineart")


if __name__ == "__main__":
    unittest.main()
