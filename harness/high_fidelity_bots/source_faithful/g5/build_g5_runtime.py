"""Build and stage the public G5 bot runtime outside this repository.

This creates a local, non-submission runtime containing:
  - G5Gym.dll and G5.Logic.dll from the original C# source
  - G5's redist model/chart files
  - the native DecisionMaking library compiled from the original C++ source

The staged runtime is large and is intentionally kept out of git.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess

REPO_URL = "https://github.com/Nemandza82/g5-poker-bot.git"
COMMIT = "a2403f558f18f2d1a80effdb4102b3e49bd1e0ff"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", default="/tmp/poker-src-faithful")
    parser.add_argument("--runtime-dir", default="/tmp/poker-src-faithful/g5-runtime")
    args = parser.parse_args()

    work_dir = Path(args.work_dir)
    source_dir = work_dir / "g5-poker-bot"
    runtime_dir = Path(args.runtime_dir)

    work_dir.mkdir(parents=True, exist_ok=True)
    if not source_dir.exists():
        run(["git", "clone", REPO_URL, str(source_dir)])
    run(["git", "fetch", "--all", "--tags"], cwd=source_dir)
    run(["git", "checkout", COMMIT], cwd=source_dir)
    run(["git", "reset", "--hard", COMMIT], cwd=source_dir)

    patch_g5_for_macos(source_dir)
    build_native(source_dir)
    build_dotnet(source_dir)
    stage_runtime(source_dir, runtime_dir)

    print(f"staged G5 runtime at {runtime_dir}")
    return 0


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd))
    return subprocess.run(cmd, cwd=cwd, env=env, check=check)


def patch_g5_for_macos(source_dir: Path) -> None:
    """Apply minimal portability patches to the external checkout.

    The upstream repo targets Windows/Linux x86. These changes keep the G5
    logic intact but let the public source build on Apple Silicon:
      - use scalar range normalization instead of x86 SSE intrinsics
      - use Path.Combine instead of Windows backslashes for chart paths
    """
    range_cpp = source_dir / "src/DecisionMaking/Range.cpp"
    text = range_cpp.read_text()
    text = text.replace('#include <mmintrin.h>\n#include <emmintrin.h>\n', "")
    marker_start = "namespace\n{\n    void normalizeSSE"
    marker_end = "\n};\n\n\nRange::Range()"
    if marker_start in text and marker_end in text:
        before, rest = text.split(marker_start, 1)
        _, after = rest.split(marker_end, 1)
        text = before + "Range::Range()" + after
    old = """void Range::normalize()\n{\n    if (USE_SSE)\n        normalizeSSE(_likelihood, _length);\n    else\n        normalizeNonSSE(_likelihood, _length);\n}\n"""
    new = """void Range::normalize()\n{\n    normalizeNonSSE(_likelihood, _length);\n}\n"""
    text = text.replace(old, new)
    range_cpp.write_text(text)

    bot_state = source_dir / "src/G5.Logic/BotGameState.cs"
    text = bot_state.read_text()
    text = text.replace(
        'assemblyFolder + "\\\\PreFlopCharts\\\\200bb\\\\"',
        'Path.Combine(assemblyFolder, "PreFlopCharts", "200bb")',
    )
    bot_state.write_text(text)


def build_native(source_dir: Path) -> None:
    env = dict(os.environ)
    tbb_prefix = subprocess.check_output(["brew", "--prefix", "tbb"], text=True).strip()
    env["CPLUS_INCLUDE_PATH"] = f"{tbb_prefix}/include"
    env["LIBRARY_PATH"] = f"{tbb_prefix}/lib"
    env["DYLD_LIBRARY_PATH"] = f"{tbb_prefix}/lib"
    run(["make", "clean"], cwd=source_dir / "src/DecisionMaking", env=env, check=False)
    run(["make", "output"], cwd=source_dir / "src/DecisionMaking", env=env)


def build_dotnet(source_dir: Path) -> None:
    dotnet = shutil.which("dotnet") or "/opt/homebrew/opt/dotnet/bin/dotnet"
    run([dotnet, "build", str(source_dir / "src/G5Gym/G5Gym.csproj"), "-c", "Release"], check=False)


def stage_runtime(source_dir: Path, runtime_dir: Path) -> None:
    if runtime_dir.exists():
        shutil.rmtree(runtime_dir)
    runtime_dir.mkdir(parents=True)

    for item in (source_dir / "src/G5Gym/bin/Release/net8.0").iterdir():
        if item.is_file():
            shutil.copy2(item, runtime_dir / item.name)
    for item in (source_dir / "redist").iterdir():
        dest = runtime_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest)
        else:
            shutil.copy2(item, dest)

    native = source_dir / "src/DecisionMaking/libdec_making.so"
    for name in ("DecisionMaking.dll", "libDecisionMaking.dll.dylib", "libDecisionMaking.dylib"):
        shutil.copy2(native, runtime_dir / name)


if __name__ == "__main__":
    raise SystemExit(main())
