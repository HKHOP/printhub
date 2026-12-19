"""Unit tests for pure core helpers (no printer hardware needed).

Run:  PYTHONPATH=src python -m unittest discover -s tests -v
"""

import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from printhub.core.cups import (
    _clean_queue_name,
    _display_name_from_uri,
    build_print_files,
    print_files,
    list_jobs,
    _run,
)
from printhub.core.scanner import SCAN_MODES, Scanner, _dedup_scanners, copy_scan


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


class TestScannerDedup(unittest.TestCase):
    def test_canon_escl_airscan_pair_collapses_to_airscan(self):
        # Real strings observed from `scanimage -L` on a Canon G3060.
        pair = [
            Scanner("escl:https://192.168.0.121:443",
                    "a Canon G3060 series platen scanner"),
            Scanner("airscan:e0:Canon G3060 series",
                    "a eSCL Canon G3060 series ip=192.168.0.121"),
        ]
        out = _dedup_scanners(pair)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].device.startswith("airscan:"))

    def test_pair_order_independent(self):
        pair = [
            Scanner("airscan:e0:Canon G3060 series",
                    "a eSCL Canon G3060 series ip=192.168.0.121"),
            Scanner("escl:https://192.168.0.121:443",
                    "a Canon G3060 series platen scanner"),
        ]
        out = _dedup_scanners(pair)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].device.startswith("airscan:"))

    def test_distinct_scanners_kept(self):
        two = [
            Scanner("airscan:e0:Canon G3060 series",
                    "a eSCL Canon G3060 series ip=192.168.0.121"),
            Scanner("airscan:e1:Brother MFC",
                    "a eSCL Brother MFC ip=192.168.0.122"),
        ]
        self.assertEqual(len(_dedup_scanners(two)), 2)


class TestCommandHandling(unittest.TestCase):
    @patch("printhub.core.cups.subprocess.run")
    def test_missing_tool_has_install_hint(self, run):
        run.side_effect = FileNotFoundError
        with self.assertRaisesRegex(RuntimeError, "Install cups"):
            _run(["lpstat", "-p"])

    @patch("printhub.core.cups.subprocess.run")
    def test_timeout_is_actionable(self, run):
        import subprocess
        run.side_effect = subprocess.TimeoutExpired(["lp"], 12)
        with self.assertRaisesRegex(RuntimeError, "within 12 seconds"):
            _run(["lp"], timeout=12)

    @patch("printhub.core.cups._run_checked", return_value="request id is Canon-4")
    def test_print_command_options(self, run):
        print_files(["a.pdf"], "Canon", copies=2, color=False,
                    media="A4", fit_to_page=True)
        args = run.call_args.args[0]
        self.assertEqual(args[:5], ["lp", "-d", "Canon", "-n", "2"])
        self.assertIn("print-color-mode=monochrome", args)
        self.assertIn("media=A4", args)
        self.assertIn("fit-to-page", args)

    @patch("printhub.core.cups._run")
    def test_job_parser_ignores_malformed_rows(self, run):
        from unittest.mock import Mock
        run.return_value = Mock(returncode=0, stdout="printer\nCanon-3 owner 4096 Tue 12:00\n")
        jobs = list_jobs()
        self.assertEqual(len(jobs), 1)
        self.assertEqual((jobs[0].job_id, jobs[0].size), ("Canon-3", 4096))


class TestScanCopy(unittest.TestCase):
    def test_copy_streams_file_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / "scan.png", Path(folder) / "out.png"
            src.write_bytes(b"sample image bytes")
            self.assertEqual(copy_scan(src, dst), dst)
            self.assertEqual(dst.read_bytes(), src.read_bytes())


if __name__ == "__main__":
    unittest.main()
