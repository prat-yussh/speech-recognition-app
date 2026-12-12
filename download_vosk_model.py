"""Downloads offline Vosk models into ./models. Run once per model:

  python download_vosk_model.py              small English (40 MB)
  python download_vosk_model.py hi           small Hindi (42 MB)
  python download_vosk_model.py large        LARGE Indian English (1 GB, best accuracy)
  python download_vosk_model.py large us     large US English (128 MB)
  python download_vosk_model.py large hi     large Hindi (1.5 GB)
"""

import os
import sys
import urllib.request
import zipfile

from core.engines import MODELS_DIR, VOSK_LARGE_MODELS, VOSK_MODELS

BASE = "https://alphacephei.com/vosk/models/"


def progress(blocks, block_size, total):
    if total > 0:
        done = min(blocks * block_size, total)
        print(f"\r  {done / 1e6:7.0f} / {total / 1e6:.0f} MB  ({done * 100 // total}%)", end="", flush=True)


def main():
    args = [a.lower() for a in sys.argv[1:]]
    large = "large" in args
    rest = [a for a in args if a != "large"]
    if large:
        key = {"": "en-in", "en": "en-in", "in": "en-in", "us": "en-us", "hi": "hi"}.get(rest[0] if rest else "")
        if key is None:
            sys.exit("Use: large, large us, or large hi")
        name = VOSK_LARGE_MODELS[key]
    else:
        key = rest[0] if rest else "en"
        if key not in VOSK_MODELS:
            sys.exit(f"Unknown language '{key}'. Choose from: {', '.join(VOSK_MODELS)}")
        name = VOSK_MODELS[key]

    os.makedirs(MODELS_DIR, exist_ok=True)
    target = os.path.join(MODELS_DIR, name)
    if os.path.isdir(target):
        print("Model already downloaded:", target)
        return
    archive = os.path.join(MODELS_DIR, name + ".zip")
    print(f"Downloading {name} (this can take a while for large models)...")
    urllib.request.urlretrieve(BASE + name + ".zip", archive, progress)
    print("\nExtracting...")
    with zipfile.ZipFile(archive) as zip_file:
        zip_file.extractall(MODELS_DIR)
    os.remove(archive)
    print("Done. Model saved in:", target)


if __name__ == "__main__":
    main()
