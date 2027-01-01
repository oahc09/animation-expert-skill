import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from tools.rig_import import InputError, setup

ROOT = Path(__file__).resolve().parents[1]


def fixture(profile):
    return json.loads((ROOT/f"fixtures/import/{profile}-setup.json").read_text())


class RestPoseImport(unittest.TestCase):
    def test_actual_cli_same_hand_computed_pose(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"report.json"
            subprocess.run([sys.executable,"animctl","import-check","--report",str(out)],cwd=ROOT,check=True)
            reports = json.loads(out.read_text())
            self.assertEqual([r["status"] for r in reports], ["PASS","PASS"])
            for r in reports:
                self.assertEqual(r["ir"]["order"], ["body","ear"])
                for a,b in zip(r["ir"]["world"]["ear"], [0,-1,1,0,10,23]):
                    self.assertAlmostEqual(a,b)

    def test_reordered_parents_and_instance_isolation(self):
        d=fixture("spine42")
        d["bones"].reverse()
        original=copy.deepcopy(d)
        poses=[setup(d,"spine42",[]) for _ in range(100)]
        poses[0]["world"]["ear"]=(0,)*6
        self.assertTrue(all(abs(p["world"]["ear"][-1]-23)<1e-9 for p in poses[1:]))
        self.assertEqual(d,original)

    def test_mirror_shear_and_dragonbones_legacy_basis(self):
        d=fixture("dragonbones")
        bone=d["armature"][0]["bone"][0]
        bone["transform"]={"skX":90,"skY":0,"scX":-2,"scY":3}
        m=setup(d,"dragonbones",[])["world"]["body"]
        for a,b in zip(m,[-2,3,0,0,0,0]):
            self.assertAlmostEqual(a,b)
        bone["transform"]["rotate"]=11
        with self.assertRaisesRegex(InputError,"ambiguous"):
            setup(d,"dragonbones",[])

    def test_invalid_graphs(self):
        for parent,msg in [("ear","cycle: body -> ear -> body"),("gone","missing bone gone")]:
            d=fixture("spine42");d["bones"][0]["parent"]=parent
            with self.assertRaisesRegex(InputError,msg):
                setup(d,"spine42",[])
        d=fixture("spine42");d["bones"][1]["name"]="body"
        with self.assertRaisesRegex(InputError,"duplicate"):
            setup(d,"spine42",[])

    def test_unsupported_and_versions(self):
        for profile,d,path in [
            ("spine42", {**fixture("spine42"),"ik":[]},"/ik"),
            ("dragonbones", {**fixture("dragonbones"),"version":"5.6"},"/version"),
            ("spine42", {**fixture("spine42"),"skeleton":{"spine":"4.20.0"}},"/skeleton/spine")]:
            with self.assertRaisesRegex(InputError,path):
                setup(d,profile,[])

    def test_invalid_inputs_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"authored.json"; raw=b'{"skeleton":{"spine":"4.2"},"bones":[{"name":"b","x":"3"}]}'
            src.write_bytes(raw)
            out=Path(tmp)/"report.json"
            cmd=[sys.executable,"animctl","import-check","--profiles","spine42","--input",str(src),"--report"]
            self.assertEqual(subprocess.run(cmd+[str(out)],cwd=ROOT).returncode,2)
            row=json.loads(out.read_text())[0]
            self.assertEqual(row["status"],"FAIL")
            self.assertIn("/bones/0/x",row["error"])
            self.assertEqual(subprocess.run(cmd+[str(src)],cwd=ROOT,capture_output=True).returncode,2)
            self.assertEqual(src.read_bytes(),raw)
