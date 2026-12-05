"""Download the X5 RetailHero files (scikit-uplift mirror) and verify their MD5.

Usage: python src/fetch_data.py [data_dir]   (default data/raw). Skips files already downloaded.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://github.com/maks-sh/scikit-uplift-data/releases/download/x5-v1/{}"
# Checksums published in scikit-uplift (sklift/datasets/datasets.py, v0.6.0).
MD5 = {
    "uplift_train.csv.gz": {"2720bbb659daa9e0989b2777b6a42d19", "1e8cc349ec573a25a3ae476938dc6c74"},
    "clients.csv.gz": {"b9cdeb2806b732771de03e819b3354c5"},
    "purchases.csv.gz": {"48d2de13428e24e8b61d66fef02957a8", "9930b62febb9b321b35d6dabc06d5bb1"},
}


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def main(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, valid in MD5.items():
        path = data_dir / name
        if not path.exists():
            print(f"downloading {name} ...", flush=True)
            urllib.request.urlretrieve(URL.format(name), path)
        if md5(path) not in valid:
            raise SystemExit(f"{name}: checksum mismatch, delete it and run again")
        print(f"{name}: ok ({path.stat().st_size / 1e6:,.0f} MB)")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
