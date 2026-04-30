# High-Fidelity Opponent Track

This directory is for heavier benchmark opponents than the lightweight zoo.
It separates opponent fidelity from opponent branding so benchmark results do
not overstate what was actually reproduced.

## Fidelity Tiers

- `archetype`: original, hand-written behavioral approximation.
- `partial-port`: key public strategy ideas are ported, but the original engine,
  variant, or full source is not running.
- `source-faithful`: original permissively licensed code runs with only a thin
  Fullhouse adapter.
- `solver-blueprint`: a compact abstracted strategy table is used at runtime;
  it is not full no-limit Hold'em GTO unless explicitly documented.

## Runtime Rules

High-fidelity runtime bots must still expose `def decide(game_state: dict) ->
dict`, return only Fullhouse legal action dictionaries, and avoid network calls
or runtime file I/O. Offline build or training workflows may use heavier tools,
but their generated runtime artifacts must document the simplifications.

