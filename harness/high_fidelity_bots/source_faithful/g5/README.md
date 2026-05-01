# G5 Source-Faithful Opponent

This is a local-only training opponent. It loads the public MIT-licensed G5
C# decision layer and native C++ decision library through G5's `G5Gym` API, then
adapts Fullhouse `game_state` callbacks into that stateful API.

Build the external runtime:

```bash
.venv/bin/python -m pip install pythonnet
.venv/bin/python harness/high_fidelity_bots/source_faithful/g5/build_g5_runtime.py
```

Run a smoke match:

```bash
DOTNET_ROOT=/opt/homebrew/opt/dotnet/libexec \
G5_RUNTIME_DIR=/tmp/poker-src-faithful/g5-runtime \
.venv/bin/python fullhouse-engine/sandbox/match.py \
  harness/high_fidelity_bots/source_faithful/g5/bot.py \
  fullhouse-engine/bots/template/bot.py \
  --hands 5 --json
```

This bot is not hackathon-submission compatible. It uses runtime file I/O,
Python.NET, .NET, native libraries, and large G5 model/chart files. `bot2`
does not import it.
