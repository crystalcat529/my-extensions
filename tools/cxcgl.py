"""Build the local CxC GL module with its Keiyoushi 1.6 toolchain."""
import os
from pathlib import Path
import shutil
import subprocess


def compile_cxcgl(source, work, sdk, key):
    paths = ["gradle", "gradlew", "gradle.properties", "settings.gradle.kts",
             "build.gradle.kts", "core", "common", "compiler", "stub", "lint-rules",
             "lib", ".editorconfig", "ktlintCodeStyle.xml"]
    archive = subprocess.check_output(["git", "-C", source, "archive", "HEAD", *paths])
    work.mkdir()
    subprocess.run(["tar", "-xf", "-", "-C", work], input=archive, check=True)
    folder = Path("src/zh/cxcgl")
    shutil.copytree(source / folder, work / folder, ignore=shutil.ignore_patterns("build", ".gradle", ".DS_Store"))
    (work / "signingkey.jks").symlink_to(key.resolve())
    java = os.getenv("JAVA_HOME_25") or subprocess.check_output(
        ["/usr/libexec/java_home", "-v", "25"], text=True).strip()
    subprocess.run(["./gradlew", "--no-daemon", ":src:zh:cxcgl:assembleRelease"],
                   cwd=work, env=dict(os.environ, ANDROID_HOME=str(sdk), JAVA_HOME=java), check=True)
    return work / folder / "build"
