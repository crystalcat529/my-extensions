"""Build local extensions with its Keiyoushi 1.6 toolchain."""
import os
from pathlib import Path
import shutil
import subprocess


def compile_release(source, work, sdk, key, modules):
    paths = ["gradle", "gradlew", "gradle.properties", "settings.gradle.kts",
             "build.gradle.kts", "core", "common", "compiler", "stub", "lint-rules",
             "lib", ".editorconfig", "ktlintCodeStyle.xml"]
    archive = subprocess.check_output(["git", "-C", source, "archive", "HEAD", *paths])
    work.mkdir()
    subprocess.run(["tar", "-xf", "-", "-C", work], input=archive, check=True)
    for module in modules:
        folder = Path("src/zh") / module
        shutil.copytree(source / folder, work / folder, ignore=shutil.ignore_patterns("build", ".gradle", ".DS_Store"))
    (work / "signingkey.jks").symlink_to(key.resolve())
    java = os.getenv("JAVA_HOME_25") or subprocess.check_output(
        ["/usr/libexec/java_home", "-v", "25"], text=True).strip()
    subprocess.run(["./gradlew", "--no-daemon", *(f":src:zh:{m}:assembleRelease" for m in modules),
                    *(f":src:zh:{m}:lintRelease" for m in modules)],
                   cwd=work, env=dict(os.environ, ANDROID_HOME=str(sdk), JAVA_HOME=java), check=True)
