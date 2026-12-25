"""Check the repo offline, including the actual APK signatures."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

from build import MODULES, PREFIX, ROOT, encode, legacy


def check(ok, reason):
    if not ok:
        raise SystemExit(reason)


def main():
    index = json.loads((ROOT / "index.json").read_text())
    rows = index["extensionList"]["extensions"]
    check([row["packageName"] for row in rows] == [PREFIX + m for m in MODULES], "Unexpected package list")
    with tempfile.TemporaryDirectory() as tmp:
        check(gzip.decompress((ROOT / "index.pb").read_bytes()) ==
              gzip.decompress(encode(index, Path(tmp))), "Protobuf and JSON differ")
    check(json.loads((ROOT / "index.min.json").read_text()) == list(map(legacy, rows)), "Legacy index differs")
    check(json.loads((ROOT / "repo.json").read_text())["meta"]["signingKeyFingerprint"] ==
          index["signingKey"], "Legacy fingerprint differs")
    sdk = Path(os.getenv("ANDROID_HOME", Path.home() / "Library/Android/sdk"))
    tools = sdk / "build-tools/35.0.0"
    for row in rows:
        apk = ROOT / "apk" / legacy(row)["apk"]
        icon = ROOT / "icon" / (row["packageName"] + ".png")
        check(icon.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Invalid icon")
        check(row["resources"]["iconUrl"].endswith("/icon/" + icon.name), "Wrong icon URL")
        cert = subprocess.check_output([tools / "apksigner", "verify", "--print-certs", apk], text=True)
        check("certificate SHA-256 digest: " + index["signingKey"] in cert, "Signer mismatch")
        info = subprocess.check_output([tools / "aapt", "dump", "badging", apk], text=True)
        check(f"name='{row['packageName']}' versionCode='{row['versionCode']}' versionName='{row['versionName']}'"
              in info, "APK metadata mismatch")
        with ZipFile(apk) as archive:
            dex = b"".join(archive.read(path) for path in archive.namelist() if path.endswith(".dex"))
            for source in row["sources"]:
                check(all(source[key].encode() in dex for key in ("name", "homeUrl")), "APK source mismatch")
        print(apk.name, "OK")


if __name__ == "__main__":
    main()
