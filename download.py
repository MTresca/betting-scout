"""Download the Wyscout open dataset (Pappalardo et al., CC BY 4.0) from a pinned GitHub mirror."""
import io, pathlib, urllib.request, zipfile

BASE = ("https://raw.githubusercontent.com/koenvo/wyscout-soccer-match-event-dataset/"
        "ebc4c54c1093c420a81ce442c69e4186fab33bb4/raw_data/")

def main(out: pathlib.Path = pathlib.Path("data")) -> None:
    out.mkdir(exist_ok=True)
    for name in ("players.json", "teams.json", "matches.zip", "events.zip"):
        print("downloading", name)
        blob = urllib.request.urlopen(BASE + name, timeout=300).read()
        if name.endswith(".zip"):
            zipfile.ZipFile(io.BytesIO(blob)).extractall(out)
        else:
            (out / name).write_bytes(blob)

if __name__ == "__main__":
    main()
