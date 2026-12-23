"""Data brand untuk video Remotion harus dari config/akun.yaml Dalang."""

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_data_brand_dibaca_dari_dalang_bukan_proyek_lama(tmp_path):
    """Video W50 pernah memuat akun skit lama karena brand dibaca dari folder proyek lama."""
    kode = ("from pathlib import Path; from racik import paths, prepare; paths.PUBLIC = Path(r'%s'); "
            "import json; print(json.dumps(prepare._brand('skit')))" % tmp_path)
    r = subprocess.run([sys.executable, "-c", kode], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONUTF8": "1"})
    assert r.returncode == 0, r.stderr[-500:]
    brand = json.loads(r.stdout.strip().splitlines()[-1])
    punya_dalang = yaml.safe_load((ROOT / "config" / "akun.yaml").read_text(encoding="utf-8"))
    assert brand["instagram"] == punya_dalang["instagram"]["main"]
    assert brand["nama"] == punya_dalang["nama_akun"] and brand["logo"] is None
