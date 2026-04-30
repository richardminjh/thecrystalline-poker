# External Public Opponent Pool

This directory contains Fullhouse-compatible opponent adapters derived from
public poker-bot research and competition archetypes. The tracked files are
original adapters, not vendored copies of third-party bot code.

Rules for this pool:

- Only permissively licensed sources may be adapted into runnable tracked code.
- GPL or unlicensed repositories stay reference-only unless the repo explicitly
  accepts the licensing implications.
- Every source must be listed in `manifest.json` with URL, commit SHA, license,
  original game variant, and adaptation notes.
- Runtime adapters must expose exactly `def decide(game_state: dict) -> dict`,
  perform no network or file I/O, and use only Fullhouse-allowed imports.
