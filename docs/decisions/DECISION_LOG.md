# Decision Log

Append non-trivial architecture, strategy, and repo-shape decisions here.

## 2026-04-28-01 — Make bot2 the only active bot

**Context:** The repo contained the original `bot/` prototype, an archived
champion, Ralph-loop mutation code, old progress logs, and a newer `bot2`
rewrite. The mixed state made tests and docs point at different bots.

**Options considered:** Keep both bots and document the split / move v1 to an
archive directory / remove v1 artifacts from the active tree.

**Decision:** Remove the tracked v1 bot, archived champion, Ralph-loop files,
old generated research/progress artifacts, and Claude-era summary docs. Keep
`bot2`, bot2 tests, adversary bots, and harnesses that directly test bot2.

**Reversibility:** Medium. The deleted files remain recoverable from git
history, but active docs and tests now assume bot2.

**Triggers for revisit:** A specific v1 component proves stronger than bot2 and
is intentionally ported into `bot2` with tests.

## 2026-04-28-02 — Generate a one-file submission artifact

**Context:** `bot2/bot.py` works locally by importing the surrounding `bot2`
package, but the Fullhouse engine submission contract is one `bot.py` file.

**Options considered:** Submit the package anyway / manually maintain a
single-file copy / generate a single-file artifact from the package.

**Decision:** Add `harness/build_submission.py`, which embeds the bot2 module
sources into `submission/bot.py`. The generated file installs modules from
in-memory strings and performs no runtime file I/O.

**Reversibility:** Easy. The builder is offline tooling; package development is
unchanged.

**Triggers for revisit:** The submission portal accepts multi-file packages, or
the generated loader conflicts with sandbox policy.

## 2026-04-28-03 — Retarget compliance to bot2

**Context:** `tests/test_compliance.py` scanned and imported `bot/`, which meant
the active rewrite could avoid the main sandbox-contract checks.

**Options considered:** Keep separate v1/v2 compliance scripts / parameterize
the old script / make the script target bot2 directly.

**Decision:** Make the compliance script target `bot2` directly. The repo now
has one active bot, so configurability would add little value.

**Reversibility:** Easy.

**Triggers for revisit:** Multiple active bot packages are intentionally
supported again.

## 2026-04-30-01 — Prefer no-Aggressor exploit overlays

**Context:** A 50-seed no-Aggressor 6-max diagnostic with a copied Shark seat
showed TheCrystalline was stable and profitable, but likely left value on the
table against passive/tight reference bots.

**Options considered:** Retune the whole strategy / keep tuning for Aggressor /
add narrow exploit overlays for passive folders and calling stations.

**Decision:** Add low-variance exploit overlays only: wider late-position
steals versus tight/passive remaining players, more c-bets versus opponents
that fold to aggression, thinner small value bets versus calling stations and
passive checkers, and tighter river calls versus passive river aggression.

**Reversibility:** Easy. The overlays sit on top of the existing range/equity
policy and can be disabled or narrowed without changing the engine interface.

**Triggers for revisit:** No-Aggressor sweeps lose the 0% bust profile, worst
seed degrades materially, or a real contest field proves aggressive enough that
the steal/value overlays are counter-exploited.

## 2026-04-30-02 — Cap early and oversized preflop stack-offs

**Context:** A 200-seed no-Aggressor diagnostic showed most severe losses came
from non-nutted hands shoving over huge 4-bets after the effective stack had
dropped low enough to trigger push-fold logic before 4-bet defense.

**Options considered:** Keep all QQ+/AK stack-offs / fold all non-AA hands to
large 4-bets / make the early-game rule stricter than later hands.

**Decision:** Handle 3-bet/4-bet defense before push-fold, fold non-nutted
hands to stack-threatening 4-bets, and before hand 20 commit stacks only with
AA. Keep AA as the literal-nuts early stack-off hand; allow KK after the early
phase when existing pressure guards permit it.

**Reversibility:** Easy. The rule is localized in preflop policy.

**Triggers for revisit:** The bot misses too much value versus loose 4-bet
jammers, or later diagnostics show AA-only early stack-offs are too conservative.

## 2026-04-30-03 — Reduce one-pair BB stack-offs and default 4-bet bluffs

**Context:** After preflop stack-off caps, the remaining no-Aggressor losses
clustered around BB defenses that stacked off postflop with one-pair hands, and
AKs/A5s 4-bet lines that folded to value-heavy jams.

**Options considered:** Keep pressure high postflop / cap all BB-defense hands /
only cap one-pair or overpair holdings while preserving two-pair-plus. Keep AKs
as a default 4-bet / move AKs to calls / keep A5s blocker 4-bet by default.

**Decision:** Add a BB-defense commitment cap for one-pair/overpair holdings
facing large flop/turn aggression after calling a preflop raise. Default
4-bets are now AA/KK only; AKs/AKo call normal 3-bets, and light 4-bets are
only reintroduced versus reliably loose 3-bettors.

**Reversibility:** Easy. Both changes are localized policy overlays.

**Triggers for revisit:** Shark-only sweeps show lost value from over-folding
BB defenses, or loose 3-bettor fields punish the tighter default 4-bet range.
