"""Write or replay one session of cross-sectional Gold features."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.features.universe_snapshot import build


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=date.fromisoformat)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--as-of", help="Only use manifests and observations available by this ISO timestamp")
    group.add_argument("--replay", help="Recompute and compare an immutable v2 manifest")
    args = parser.parse_args()
    key, manifest = build(args.session, as_of=args.as_of, replay=args.replay)
    print(json.dumps({"manifest": key, "rows": manifest["rows"], "symbols": len(manifest["inputs"])}))
