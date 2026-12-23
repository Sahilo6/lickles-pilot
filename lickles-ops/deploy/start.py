"""Container entry point: fetch the workbooks from the private bucket, then start the app."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import cloud  # noqa: E402

data = Path(os.environ.get("LICKLES_DATA", HERE / "data" / "real"))
if cloud.BUCKET:
    names = cloud.pull("real", data)
    print(f"Workbooks fetched from the bucket: {len(names)}")
    cloud.pull("sessions", HERE / "runtime" / "sessions")
missing = [n for n in ("tracker.xlsx", "production_plan.xlsx", "raw_material_calculator.xlsx") if not (data / n).exists()]
if missing:
    sys.exit(f"Missing workbooks in {data}: {', '.join(missing)}")
os.chdir(HERE)
os.execv(sys.executable, [sys.executable, "-W", "ignore", "server.py"])
