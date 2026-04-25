# Lessons

Append a lesson here every time Rex corrects course or a mistake gets caught. Future Claude sessions read this at session start.

---

## 2026-04-25-L01 — Verify the engine before designing exploits around it
**Mistake pattern:** Initial brief assumed an emoji/text channel between bots existed. The engine has no such channel.
**Rule:** Before treating any "creative exploit" as an architecture pillar, read the engine README and source. Verify the exploit surface exists in the code, not just in the user's brief.
**Test:** Could a competent reader of the engine code see this surface? If not, drop it.

---

## 2026-04-25-L02 — Rex doesn't know poker — encode the domain in the KB
**Mistake pattern:** Tempting to ask Rex strategic poker questions ("should we 3-bet wider OOP?"). He has stated he doesn't know the game.
**Rule:** The strategy KB at `docs/kb/poker-strategy-kb.md` is canonical. Treat decisions as Claude→Claude handoffs, not Claude→Rex. Rex audits, doesn't decide.
**Test:** If a question requires poker knowledge to answer, answer it from the KB. If the KB doesn't cover it, expand the KB first.

---

## 2026-04-25-L03 — Time-pressure framing is forbidden in this project
**Mistake pattern:** Saying "this fits in a hackathon timeline" or "ships fast enough."
**Rule:** Recommend choices on technical merit only. Rex tracks his own clock.
**Test:** If a recommendation justification mentions time, deadlines, or speed-of-build, rewrite it.
