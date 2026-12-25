"""Build the personal extension repository."""
import argparse
from cxcgl import compile_cxcgl
import gzip
import hashlib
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
OLD_MODULES = ("mmcg18h", "mmcg18hd")
MODULES = (*OLD_MODULES, "cxcgl")
PREFIX = "eu.kanade.tachiyomi.extension.zh."


def export(source, ref, work):
    paths = ["gradle", "gradlew", "gradle.properties", "settings.gradle.kts",
             "build.gradle.kts", "buildSrc", "common.gradle", "core", "utils",
             "ktlintCodeStyle.xml", ".editorconfig", *(f"src/zh/{m}" for m in OLD_MODULES)]
    archive = subprocess.check_output(["git", "-C", source, "archive", ref, *paths])
    subprocess.run(["tar", "-xf", "-", "-C", work], input=archive, check=True)


def compile_release(work, sdk, key):
    if not key or not key.is_file() or not all(os.getenv(k) for k in
                                               ("KEY_STORE_PASSWORD", "ALIAS", "KEY_PASSWORD")):
        raise SystemExit("Set KEYSTORE, KEY_STORE_PASSWORD, ALIAS and KEY_PASSWORD (see README).")
    (work / "signingkey.jks").symlink_to(key.resolve())
    subprocess.run(["./gradlew", "--no-daemon", *(f":src:zh:{m}:assembleRelease" for m in OLD_MODULES)],
                   cwd=work, env=dict(os.environ, ANDROID_HOME=str(sdk)), check=True)


def field(pattern, text):
    match = re.search(pattern, text)
    if not match:
        raise SystemExit(f"Unsupported source or package metadata: {pattern}")
    return match[1]


def source_info(kotlin):
    if re.search(r"override\s+val\s+(id|versionId)\b", kotlin):
        raise SystemExit("Custom source IDs require explicit metadata.")
    def literal(prop):
        return field(rf'override val {prop}\s*(?::\s*String)?\s*=\s*"([^"$]+)"', kotlin)
    name, lang = literal("name"), literal("lang")
    # HttpSource.generateId(name, lang, versionId = 1)
    digest = hashlib.md5(f"{name.lower()}/{lang}/1".encode()).digest()
    source_id = int.from_bytes(digest[:8], "big") & (2**63 - 1)
    return dict(id=str(source_id), name=name, language=lang, homeUrl=literal("baseUrl"))


def inspect(module, work, builds, tools, variant, base):
    folder = Path("src/zh") / module
    config = (work / folder / "build.gradle").read_text()
    name = field(r"extName = '([^']+)'", config)
    code = field(r"extVersionCode = (\d+)", config)
    package = PREFIX + module
    kotlin = work / folder / "src" / package.replace(".", "/") / f"{name}.kt"
    source = source_info(kotlin.read_text())
    version = f"1.4.{code}"
    output = builds / folder / "build/outputs/apk" / variant
    metadata = json.loads((output / "output-metadata.json").read_text())
    artifact, = metadata["elements"]
    apk = output / artifact["outputFile"]
    fingerprint, icon = apk_details(apk, tools, package, code, version, variant)
    resources = dict(apkUrl=f"{base}/apk/{apk.name}", iconUrl=f"{base}/icon/{package}.png")
    warning = "CONTENT_WARNING_NSFW" if "isNsfw = true" in config else "CONTENT_WARNING_SAFE"
    entry = dict(name=name, packageName=package, resources=resources, extensionLib="1.4",
                 versionCode=code, versionName=version, contentWarning=warning, sources=[source])
    return fingerprint, entry, apk, icon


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


def add_cxcgl(build, tools, base, rows, out):
    info = json.loads((build / "keiyoushi-source-info.json").read_text())
    apk, = (build / "outputs/apk/release").glob("*.apk")
    jar, = (build / "outputs/jar/release").glob("*.jar")
    package = PREFIX + "cxcgl"
    code = str(info["versionCode"])
    fingerprint, icon = apk_details(apk, tools, package, code, info["versionName"], "release")
    if info["packageName"] != package or fingerprint != rows[0][0]:
        raise SystemExit("CxC GL package or certificate mismatch")
    source, = info["sources"]
    resources = dict(apkUrl=f"{base}/apk/{apk.name}", iconUrl=f"{base}/icon/{package}.png",
                     jarUrl=f"{base}/jar/{jar.name}")
    entry = dict(name=info["name"], packageName=package, resources=resources,
                 extensionLib=info["extensionLib"], versionCode=code, versionName=info["versionName"],
                 contentWarning={1: "CONTENT_WARNING_SAFE", 2: "CONTENT_WARNING_MIXED",
                                 3: "CONTENT_WARNING_NSFW"}[info["contentWarning"]],
                 sources=[dict(id=str(source["id"]), name=source["name"], language=source["lang"],
                               homeUrl=source["baseUrl"])])
    (out / "jar").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(jar, out / "jar" / jar.name)
    return fingerprint, entry, apk, icon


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
    for folder in ("apk", "icon"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    links = []
    for _, entry, apk, icon in rows:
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
    parser.add_argument("--ref", default="custom-source")
    parser.add_argument("--repo", default="crystalcat529/my-extensions")
    parser.add_argument("--cxcgl-build", type=Path, help="Import a signed CxC GL build and keep published 1.4 APKs")
    parser.add_argument("--preview", action="store_true", help="Reuse existing local debug APKs")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    args.out = args.out or (ROOT / ".preview" if args.preview else ROOT)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("--repo must be OWNER/NAME")
    sdk = Path(os.getenv("ANDROID_HOME", Path.home() / "Library/Android/sdk"))
    tools = sdk / "build-tools/35.0.0"
    base = f"https://raw.githubusercontent.com/{args.repo}/repo"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        key = Path(os.environ["KEYSTORE"]) if os.getenv("KEYSTORE") else None
        if args.cxcgl_build:
            if args.preview:
                parser.error("--preview and --cxcgl-build cannot be combined")
            published = json.loads((ROOT / "index.json").read_text())["extensionList"]["extensions"]
            packages = {e["packageName"]: e for e in published}
            rows = []
            for module in OLD_MODULES:
                entry = packages[PREFIX + module]
                apk = ROOT / "apk" / legacy(entry)["apk"]
                fingerprint, icon = apk_details(apk, tools, entry["packageName"], entry["versionCode"],
                                                entry["versionName"], "release")
                resources = dict(apkUrl=f"{base}/apk/{apk.name}", iconUrl=f"{base}/icon/{PREFIX}{module}.png")
                rows.append((fingerprint, dict(entry, resources=resources), apk, icon))
        else:
            export(args.source, args.ref, work)
            if not args.preview:
                compile_release(work, sdk, key)
            rows = [inspect(m, work, args.source if args.preview else work, tools,
                            "debug" if args.preview else "release", base) for m in OLD_MODULES]
        if not args.preview:
            build = args.cxcgl_build or compile_cxcgl(args.source, work / "modern", sdk, key)
            rows.append(add_cxcgl(build, tools, base, rows, args.out))
        write_repo(rows, f"https://github.com/{args.repo}", work, args.out)
    print(f"{'DEBUG preview' if args.preview else 'Release'}: {args.out}/index.pb")


if __name__ == "__main__":
    main()
