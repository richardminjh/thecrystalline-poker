# Decision Log

Append non-trivial architecture, strategy, and repo-shape decisions here.

## 2026-04-28-01 — Make bot2 the only active bot

**Context:** The repo contained inactive bot experiments, generated progress
logs, and the newer `bot2` implementation. The mixed state made tests and docs
point at different targets.

**Options considered:** Keep both bots and document the split / move v1 to an
archive directory / remove v1 artifacts from the active tree.

**Decision:** Remove inactive bot experiments, generated research/progress
artifacts, and stale summary docs. Keep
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

**Decision:** Add `harness/build_submission.py`, which flattens the bot2 module
sources into `submission/bot.py`, strips package-only imports, and keeps the
generated artifact free of runtime file I/O.

**Reversibility:** Easy. The builder is offline tooling; package development is
unchanged.

**Triggers for revisit:** The submission portal accepts multi-file packages, or
the generated flat file conflicts with sandbox policy.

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

## 2026-06-04-01 — Add finals turn/river risk layer

**Context:** Qualifier hand histories showed that the bot could win very large
pots but also lost too much by paying off or escalating with marginal made
hands under credible turn and river pressure.

**Options considered:** Leave the qualifier bot unchanged / broadly tighten all
top-pair and two-pair spots / add narrow pressure-specific caps.

**Decision:** Add a postflop risk layer after the baseline equity decision and
before the existing commitment caps. The layer only affects turn and river
risk actions. It caps weak or medium top pair, second pair, weak pair,
board-assisted two pair, non-set trips, and exposed straights/trips/two-pair on
four-flush or super-connected boards when pressure is large, repeated, or
terminal. It explicitly preserves full house+, flushes, clean sets, premium
preflop all-ins, and ordinary value betting without credible pressure.

**Reversibility:** Medium. The layer is localized in `bot2/postflop.py` and
covered by targeted tests, but it encodes several tournament-derived risk
categories.

**Triggers for revisit:** A/B sweeps show systematic value loss in large
winning hands, or real match histories show opponents bluffing large enough
that the folds become over-exploitable.

## 2026-06-04-02 — Fold impossible policy checks

**Context:** The action converter previously interpreted a policy `check` while
facing a bet as a `call`. That made sense as a forgiving fallback, but it could
turn an upstream safety decision into an accidental call-off.

**Options considered:** Keep check-to-call compatibility / raise an exception /
convert impossible checks to folds.

**Decision:** Convert policy `check` to `fold` whenever `can_check` is false.
This keeps free checks intact while making the unsafe path fail closed.

**Reversibility:** Easy. The behavior is isolated in `bot2/decide.py`.

**Triggers for revisit:** Engine traces prove that `can_check` is unreliable
and the bot is folding spots where the engine would have accepted a check.

## 2026-06-08-01 — Keep generated artifacts out of public source

**Context:** The repo accumulated local finals audit JSONs, generated
submission files, variant snapshots, engine clones, and virtualenv/cache
directories. These are useful locally but noisy in a first public repository.

**Options considered:** Commit every artifact / commit selected reports / keep
only source, tests, docs, and reproducible harness code.

**Decision:** Keep `bot2`, tests, harness code, and curated docs as the public
source of truth. Ignore generated `submission/`, archive outputs, local
variants, engine clones, virtualenvs, and cache files.

**Reversibility:** Easy. Generated artifacts can be rebuilt locally or recovered
from private experiment folders if needed.

**Triggers for revisit:** A public release needs to include an exact frozen
submission artifact for archival or reproducibility reasons.
