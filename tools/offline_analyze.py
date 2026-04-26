from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = PROJECT_ROOT / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from services.analysis_pipeline import run_analysis
from services.audio_preprocess import extract_representative_segment


def main() -> None:
    parser = argparse.ArgumentParser(description="Run offline music analysis on a 15s representative segment.")
    parser.add_argument("--input", required=True, help="Path to source audio.")
    parser.add_argument("--output-dir", default="offline_outputs", help="Directory for source_15s.wav and analysis_report.json.")
    parser.add_argument("--duration", type=int, default=15, help="Representative segment length.")
    args = parser.parse_args()

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    file_bytes = Path(args.input).read_bytes()
    segment = extract_representative_segment(file_bytes, segment_duration_seconds=args.duration)
    source_path = output_dir / "source_15s.wav"
    source_path.write_bytes(segment["bytes"])

    result = run_analysis(source_path.name, segment["bytes"], analyze_mode="完整分析")
    result["segment"] = {
        "start_seconds": segment["start_seconds"],
        "end_seconds": segment["end_seconds"],
        "duration_seconds": segment["duration_seconds"],
        "original_duration_seconds": segment["original_duration_seconds"],
    }

    report_path = output_dir / "analysis_report.json"
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
