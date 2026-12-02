"""Download fixed public model snapshots; local images are never uploaded."""

import argparse
import hashlib
import json
from pathlib import Path
import time
import urllib.request

from framework.io import write_json


def download(url: str, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    # A tracked LFS pointer is a locator, not a downloaded model payload.
    pointer = (target.is_file() and target.stat().st_size < 1024
               and target.read_bytes().startswith(b"version https://git-lfs.github.com/spec/v1"))
    if not target.is_file() or pointer:
        partial = target.with_suffix(target.suffix + ".part")
        for attempt in range(3):
            try:
                offset = partial.stat().st_size if partial.exists() else 0
                headers = {"User-Agent": "ECE253-restoration-research/0.2"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as response:
                    append = offset and response.status == 206
                    written = offset if append else 0
                    checkpoint = written
                    with partial.open("ab" if append else "wb") as stream:
                        while block := response.read(1024*1024):
                            stream.write(block)
                            written += len(block)
                            if written - checkpoint >= 64*1024*1024:
                                print(f"{target.name}: {written//(1024*1024)} MiB", flush=True)
                                checkpoint = written
                partial.replace(target)
                break
            except (OSError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(2)
    with target.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def setup(output: str) -> Path:
    root = Path(output).resolve()
    records = []
    sources = [("microsoft/trocr-base-handwritten", "trocr", None),
               ("DaVinciCode/doctra-docres-main", "docres", {"docres.pkl"})]
    for repo, folder, explicit in sources:
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true", timeout=60) as response:
            metadata = json.load(response)
        revision = metadata["sha"]
        for entry in metadata["siblings"]:
            name = entry["rfilename"]
            if explicit is not None:
                include = name in explicit
            else:
                include = name == "model.safetensors" or ("/" not in name and name.endswith((".json", ".txt")))
            if not include:
                continue
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true"
            target = root / folder / name
            print(f"Downloading {repo}/{name}", flush=True)
            digest = download(url, target)
            expected = entry.get("lfs", {}).get("sha256")
            if expected and digest != expected:
                raise ValueError(f"Checksum mismatch for {target}")
            records.append({"repo": repo, "revision": revision, "file": name, "sha256": digest,
                            "bytes": target.stat().st_size, "url": url})
    path = root / "model_sources.json"
    write_json(path, {"files": records,
                      "docres_provenance": "Community mirror states these are official weights; upstream OneDrive bytes not independently verified",
                      "image_data": "Inference runs locally; no captured images uploaded"})
    return path


def replay(sources: str, output: str) -> Path:
    """Re-download the exact URLs/revisions recorded in an existing source file."""
    record=json.loads(Path(sources).read_text(encoding='utf-8'))
    root=Path(output).resolve()
    folders={'microsoft/trocr-base-handwritten':'trocr','DaVinciCode/doctra-docres-main':'docres',
             'DaVinciCode/doctra-docres-mbd':'mbd'}
    for entry in record['files']:
        name=entry['file']
        if Path(name).name!=name or entry['repo'] not in folders:
            raise ValueError('Unexpected model repository or filename in source record')
        target=root/folders[entry['repo']]/name
        actual=download(entry['url'],target)
        if actual!=entry['sha256']:
            raise ValueError(f'Checksum mismatch while replaying {target}')
    destination=root/'model_sources.json'
    write_json(destination,record)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="weights")
    parser.add_argument('--sources',help='Replay exact snapshots/checksums from a previously saved model_sources.json')
    args=parser.parse_args()
    print(replay(args.sources,args.output) if args.sources else setup(args.output))
