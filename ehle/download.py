"""Download the benchmark (or parts of it) from Hugging Face.

    python -m ehle.download --out data                    # labels + calibration only (small)
    python -m ehle.download --out data --videos            # + both views' videos
    python -m ehle.download --out data --videos --clips 0766e45a 09ede3c2
    python -m ehle.download --out data --baselines         # + released baseline predictions
"""
from __future__ import annotations

import argparse

REPO_ID = "ropedia-ai/EHLE"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--videos", action="store_true", help="also download left.mp4 / right.mp4")
    ap.add_argument("--clips", nargs="*", default=None, help="only these clip ids")
    ap.add_argument("--baselines", action="store_true", help="also download baseline prediction archives")
    ap.add_argument("--revision", default=None)
    a = ap.parse_args(argv)
    from huggingface_hub import snapshot_download
    clips = a.clips or ["*"]
    files = ["metadata/*", "README.md"]
    for c in clips:
        files += [f"clips/{c}/labels.json", f"clips/{c}/calib.json", f"clips/{c}/frames.csv"]
        if a.videos:
            files += [f"clips/{c}/left.mp4", f"clips/{c}/right.mp4"]
    if a.baselines:
        files += ["baselines/*"]
    path = snapshot_download(REPO_ID, repo_type="dataset", local_dir=a.out, allow_patterns=files, revision=a.revision)
    print("downloaded to", path)


if __name__ == "__main__":
    main()
