"""Build the personal extension repository."""
import argparse
from compile_extensions import compile_release
import gzip
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from google.protobuf import descriptor_pb2, descriptor_pool, json_format, message_factory

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("mmcg18h", "mmcg18hd", "cxcgl")
PREFIX = "eu.kanade.tachiyomi.extension.zh."


def field(pattern, text):
    match = re.search(pattern, text)
    if not match:
        raise SystemExit(f"Unsupported source or package metadata: {pattern}")
    return match[1]


def apk_details(apk, tools, package, code, version, variant):
    cert = subprocess.check_output([tools / "apksigner", "verify", "--print-certs", apk], text=True)
    fingerprint = field(r"Signer #1 certificate SHA-256 digest: ([0-9a-f]{64})", cert)
    info = subprocess.check_output([tools / "aapt", "dump", "badging", apk], text=True)
    if (not info.startswith(f"package: name='{package}' versionCode='{code}' versionName='{version}'")
            or ("application-debuggable" in info) != (variant == "debug")
            or (variant == "release" and "CN=Android Debug" in cert)):
        raise SystemExit(f"Unexpected package, version or signing mode: {apk}")
    with ZipFile(apk) as archive:
        icon = archive.read(field(r"application-icon-640:'([^']+)'", info))
    return fingerprint, icon


def read_release(module, build, tools, base, previous):
    info = json.loads((build / "keiyoushi-source-info.json").read_text())
    apk, = (build / "outputs/apk/release").glob("*.apk")
    jar, = (build / "outputs/jar/release").glob("*.jar")
    package = PREFIX + module
    code = str(info["versionCode"])
    fingerprint, icon = apk_details(apk, tools, package, code, info["versionName"], "release")
    if info["packageName"] != package or fingerprint != previous["signingKey"]:
        raise SystemExit("Release package or certificate mismatch")
    source, = info["sources"]
    resources = dict(apkUrl=f"{base}/apk/{apk.name}", iconUrl=f"{base}/icon/{package}.png",
                     jarUrl=f"{base}/jar/{jar.name}")
    entry = dict(name=info["name"], packageName=package, resources=resources,
                 extensionLib=info["extensionLib"], versionCode=code, versionName=info["versionName"],
                 contentWarning={1: "CONTENT_WARNING_SAFE", 2: "CONTENT_WARNING_MIXED",
                                 3: "CONTENT_WARNING_NSFW"}[info["contentWarning"]],
                 sources=[dict(id=str(source["id"]), name=source["name"], language=source["lang"],
                               homeUrl=source["baseUrl"])])
    old = next((e for e in previous["extensionList"]["extensions"] if e["packageName"] == package), None)
    if old and (old["sources"][0]["id"] != str(source["id"]) or int(code) < int(old["versionCode"])):
        raise SystemExit(f"Source ID changed or version decreased: {module}")
    return fingerprint, entry, apk, icon, jar


def legacy(entry):
    s = entry["sources"][0]
    return dict(name=entry["name"], pkg=entry["packageName"], lang=s["language"],
                apk=entry["resources"]["apkUrl"].split("/")[-1], code=int(entry["versionCode"]),
                version=entry["versionName"], nsfw=int(entry["contentWarning"] == "CONTENT_WARNING_NSFW"),
                sources=[dict(name=s["name"], lang=s["language"], id=s["id"], baseUrl=s["homeUrl"])])


def encode(index, work):
    # Build descriptors at runtime so protoc and Python need no matching generated bindings.
    desc = work / "schema.pb"
    subprocess.run(["protoc", "-I", ROOT / "tools", f"--descriptor_set_out={desc}", "index.proto"], check=True)
    schema = descriptor_pb2.FileDescriptorSet.FromString(desc.read_bytes()).file[0]
    cls = message_factory.GetMessageClass(descriptor_pool.DescriptorPool().Add(schema).message_types_by_name["Index"])
    data = json_format.ParseDict(index, cls()).SerializeToString(deterministic=True)
    return gzip.compress(data, mtime=0)


def write_repo(rows, website, work, out):
    if len({r[0] for r in rows}) != 1:
        raise SystemExit("All APKs must have the same signing certificate.")
    entries = [r[1] for r in rows]
    meta = dict(name="My Extensions", website=website, signingKeyFingerprint=rows[0][0])
    index = dict(name=meta["name"], badgeLabel="MY", signingKey=rows[0][0],
                 contact=dict(website=website), extensionList=dict(extensions=entries))
    binary = encode(index, work)
    for folder in ("apk", "icon", "jar"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    links = []
    for _, entry, apk, icon, jar in rows:
        shutil.copyfile(jar, out / "jar" / jar.name)
        if apk.resolve() != (out / "apk" / apk.name).resolve():
            shutil.copyfile(apk, out / "apk" / apk.name)
        (out / "icon" / (entry["packageName"] + ".png")).write_bytes(icon)
        label = html.escape(entry["sources"][0]["name"])
        warning = {"CONTENT_WARNING_MIXED": " (混合內容)", "CONTENT_WARNING_NSFW": " (18+)"}.get(entry["contentWarning"], "")
        links.append(f'<li><a href="apk/{apk.name}">{label} · {entry["versionName"]}</a>{warning}</li>')
    (out / "index.pb").write_bytes(binary)
    for filename, value in (("index.json", index), ("repo.json", dict(meta=meta)),
                            ("index.min.json", list(map(legacy, entries)))):
        (out / filename).write_text(json.dumps(value, ensure_ascii=False,
                                               indent=None if ".min." in filename else 2) + "\n")
    (out / "index.html").write_text('<!doctype html><meta charset="utf-8"><title>My Extensions</title>\n'
                                    '<h1>My Extensions</h1><ul>\n' + "\n".join(links) + "\n</ul>\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT.parent / "extensions-source")
    parser.add_argument("--repo", default="crystalcat529/my-extensions")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--preview", action="store_true", help="Build signed releases in .preview")
    parser.add_argument("--built", type=Path, help="Import signed releases from an existing project")
    args = parser.parse_args()
    args.out = args.out or (ROOT / ".preview" if args.preview else ROOT)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("--repo must be OWNER/NAME")
    sdk = Path(os.getenv("ANDROID_HOME", Path.home() / "Library/Android/sdk"))
    base = f"https://raw.githubusercontent.com/{args.repo}/repo"
    previous = json.loads((ROOT / "index.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        project = args.built or work / "modern"
        if not args.built:
            key = Path(os.environ.get("KEYSTORE", ""))
            if not key.is_file() or not all(os.getenv(k) for k in ("KEY_PASSWORD", "KEY_STORE_PASSWORD", "ALIAS")):
                parser.error("Set release signing variables (see README)")
            compile_release(args.source, project, sdk, key, MODULES)
        rows = [read_release(m, project / "src/zh" / m / "build", sdk / "build-tools/35.0.0",
                             base, previous) for m in MODULES]
        write_repo(rows, f"https://github.com/{args.repo}", work, args.out)
    print(args.out / "index.pb")


if __name__ == "__main__":
    main()
