"""Run only locally generated teaching cells, with fresh processes per layer."""
import csv
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_request import validate_request

GRAPHICS = all(importlib.util.find_spec(name) is not None for name in ("matplotlib", "PIL"))


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((ROOT / "assets/reproduction_request.example.json").read_text(encoding="utf-8"))

    def test_example_and_custom_layer(self):
        self.assertEqual(validate_request(self.spec), [])
        self.spec["layers"] = ["summary_only"]
        self.assertTrue(validate_request(self.spec))
        self.spec["layer_boundaries"] = {"summary_only": "Read the supplied means."}
        self.assertEqual(validate_request(self.spec), [])

    def test_duplicate_layers(self):
        self.spec["layers"] *= 2
        self.assertTrue(validate_request(self.spec))

    def test_missing_environment_or_boundary(self):
        self.assertTrue(validate_request(dict(self.spec, input_boundary=" ")))
        self.assertTrue(validate_request(dict(self.spec, environment=None)))

    def test_offline_portable_needs_choices(self):
        env = self.spec["environment"]
        env.update(mode="portable", network="offline")
        self.assertTrue(validate_request(self.spec))
        env.update(platform="example-os", architecture="example-cpu", include_runtime=True,
                   include_wheels=False)
        self.assertEqual(validate_request(self.spec), [])

    def test_invalid_types(self):
        env = self.spec["environment"]
        env.update(mode=[], network={})
        env["dependency_source"]["kind"] = []
        self.spec["figure_export"] = {"formats": ["bmp"], "dpi": True}
        self.assertEqual(len(validate_request(self.spec)), 5)

    def test_ambiguous_input(self):
        with tempfile.TemporaryDirectory() as td:
            spec = Path(td) / "duplicate.json"
            spec.write_text('{"layers": [], "layers": []}', encoding="utf-8")
            p = subprocess.run([sys.executable, "-B", "-X", "utf8",
                                str(ROOT / "scripts/validate_request.py"), str(spec)],
                               capture_output=True, cwd=td)
            self.assertEqual(p.returncode, 2)
            self.assertIn("Duplicate JSON key", json.loads(p.stdout)["errors"][0])


class DemoTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.demo = self.root / "合成 01"
        self.cmd = [sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/create_demo.py"), str(self.demo)]
        subprocess.run(self.cmd, cwd=self.root, check=True, capture_output=True)

    def run_cells(self, folder, notebook, suffix="", expect_ok=True):
        data = json.loads((folder / notebook).read_text(encoding="utf-8"))
        self.assertEqual(data["nbformat"], 4)
        cells = [c["source"] for c in data["cells"] if c["cell_type"] == "code"]
        source = "\n\n".join(cells) + "\n" + suffix
        env = dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(self.root / "mpl"), PYTHONPATH="")
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", source], cwd=folder,
                           capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(p.returncode == 0, expect_ok, p.stderr)
        return p

    def copy(self, name, *files):
        folder = self.root / name
        folder.mkdir()
        for f in files:
            shutil.copy2(f, folder / f.name)
        return folder

    def statistics(self):
        self.run_cells(self.demo, "01_features.ipynb")
        with (self.demo / "features.csv").open(encoding="utf-8", newline="") as stream:
            features = list(csv.DictReader(stream))
        self.assertEqual(len(features), 6)
        self.assertEqual([float(r["bias_v"]) for r in features], [0, .02, .04, .08, .1, .12])
        self.assertEqual({r["n_reads"] for r in features}, {"2"})
        dest = self.copy("移动 02", self.demo / "features.csv", self.demo / "02_statistics.ipynb")
        self.assertFalse((dest / "readings.csv").exists())
        self.run_cells(dest, "02_statistics.ipynb")
        with (dest / "summary.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["batch"] for r in rows], ["A", "B"])
        self.assertEqual([r["n_meters"] for r in rows], ["3", "3"])
        self.assertEqual([float(r["mean_bias_v"]) for r in rows], [.02, .10])
        for r in rows:
            self.assertAlmostEqual(float(r["sd_bias_v"]), .02, delta=1e-9)
        return dest / "summary.csv"

    def test_means_and_independent_entry(self):
        self.statistics()

    def test_reject_duplicate_reading(self):
        with (self.demo / "readings.csv").open("a", encoding="utf-8") as stream:
            stream.write("A,A1,1,114\n")
        p = self.run_cells(self.demo, "01_features.ipynb", expect_ok=False)
        self.assertIn("Repeated measurement ID", p.stderr)
        self.assertFalse((self.demo / "features.csv").exists())

    def test_protect_old_files(self):
        (self.demo / "readings.csv").write_text("keep", encoding="utf-8")
        result = subprocess.run(self.cmd, cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual((self.demo / "readings.csv").read_text(encoding="utf-8"), "keep")

    @unittest.skipUnless(GRAPHICS, "Requires Matplotlib and Pillow")
    def test_export_and_reconfigure(self):
        summary = self.statistics()
        dest = self.copy("移动 03", summary, self.demo / "03_plot.ipynb", self.demo / "figure_export.py")
        self.assertFalse((dest / "features.csv").exists())
        self.run_cells(dest, "03_plot.ipynb", """
exporter = FigureExporter('alt', ('png', 'png'), 96)
exporter.save(fig, 'proof')
assert exporter.pdf_book([fig], 'disabled') is None
for formats, dpi in [(['png'], True), (['pdf'], 0), (['bmp'], 96), ([], 120)]:
    try:
        exporter.configure(formats, dpi)
    except ValueError:
        continue
    raise AssertionError('Invalid export settings accepted')
for stem in ('../escape', '/unsafe', 'bad:name'):
    try:
        exporter.save(fig, stem)
    except ValueError:
        continue
    raise AssertionError('Unsafe stem accepted')
exporter.configure(['pdf'], 180)
exporter.pdf_book([fig, fig], 'book')
""")
        from PIL import Image
        for f, expected in (("figures/meter-bias.png", 180), ("alt/proof.png", 96)):
            with Image.open(dest / f) as im:
                im.load()
                self.assertAlmostEqual(im.info["dpi"][0], expected, delta=.05)
                self.assertGreater(im.width, 300)
                self.assertGreater(im.height, 200)
                self.assertLess(im.convert("L").getextrema()[0], 150)
        self.assertIn("<svg", (dest / "figures/meter-bias.svg").read_text(encoding="utf-8"))
        for f in ("figures/meter-bias.pdf", "alt/book.pdf"):
            self.assertTrue((dest / f).read_bytes().startswith(b"%PDF"))
        self.assertFalse((dest / "alt/disabled.pdf").exists())


if __name__ == "__main__":
    unittest.main()
