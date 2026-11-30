"""STEP cut files: the solid is closed, and the page's stepText() writes the same file as test_wings.step_text()."""
import json
import re
import shutil
import subprocess
import unittest
from collections import Counter
from pathlib import Path

from wingstudy.test_wings import step_text

ROOT = Path(__file__).resolve().parents[1]
# A half-wing outline as the cut-file buttons draw it: leading edge, tip, trailing edge back to the root (mm). Includes a
# run of equal chords (collinear trailing edge) and a repeated point, which must be dropped.
XY = [[0, 0], [330, 0], [330, 80], [314.3, 93.1], [300, 106], [150, 200], [100, 200], [100, 200], [0, 200]]


def entities(text):
    return dict(re.findall(r"^#(\d+)=(.*);$", text, re.M))


class StepSolid(unittest.TestCase):
    def setUp(self):
        self.text = step_text(XY, 0.5, "test", "test wing", "2026-01-01T00:00:00")
        self.E = entities(self.text)

    def test_closed_shell(self):
        E = self.E
        kind = lambda k: E[k].split("(")[0]
        faces = [k for k in E if kind(k) == "ADVANCED_FACE"]
        edges = [k for k in E if kind(k) == "EDGE_CURVE"]
        verts = [k for k in E if kind(k) == "VERTEX_POINT"]
        n = len(XY) - 1                                       # one repeated point dropped
        self.assertEqual((len(verts), len(edges), len(faces)), (2 * n, 3 * n, n + 2))
        self.assertEqual(len(verts) - len(edges) + len(faces), 2)
        uses = Counter()
        for f in faces:
            bound = re.search(r"\(#(\d+)\)", E[f]).group(1)
            loop = re.search(r"#(\d+)", E[bound]).group(1)
            for oe in re.findall(r"#(\d+)", E[loop]):
                e, sense = re.search(r"\*,\*,#(\d+),\.(T|F)\.", E[oe]).groups()
                uses[(e, sense)] += 1
        for e in edges:                                       # each edge once forward, once reversed
            self.assertEqual((uses[(e, "T")], uses[(e, "F")]), (1, 1), e)

    def test_thickness_and_units(self):
        z = {float(m) for m in re.findall(r"CARTESIAN_POINT\('',\([^,]+,[^,]+,([^)]+)\)\)", self.text)}
        self.assertEqual(z, {0.0, 0.5})
        self.assertIn("SI_UNIT(.MILLI.,.METRE.)", self.text)
        self.assertTrue(self.text.isascii())


@unittest.skipUnless(shutil.which("node"), "node not installed")
class StepMatchesPage(unittest.TestCase):
    def test_same_bytes(self):
        html = (ROOT / "wingstudy" / "elastic_atlas.html").read_text(encoding="utf-8")
        src = html[html.index("function stepText("):html.index("// end stepText")]
        js = src + f"\nprocess.stdout.write(stepText({json.dumps(XY)},0.5,'test','test wing','2026-01-01T00:00:00'));"
        out = subprocess.run(["node", "-e", js], capture_output=True, check=True).stdout.decode("utf-8")
        self.assertEqual(out, step_text(XY, 0.5, "test", "test wing", "2026-01-01T00:00:00"))


if __name__ == "__main__":
    unittest.main()
