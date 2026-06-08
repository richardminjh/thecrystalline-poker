# Lessons

## Engine Surface First

Before designing an exploit, verify that the engine exposes the surface. The
Fullhouse engine only lets bots return action dicts; there is no text channel,
emoji channel, or opponent-visible timing channel.

## One Active Bot

Do not split future work between `bot/` and `bot2/`. The active implementation
is `bot2`; deleted legacy code should be recovered from git only when there is a
specific, tested porting reason.

## Package Code Is Not Submission Code

Local package loading can hide submission problems. Any meaningful bot change
must be checked against generated `submission/bot.py`, not only `bot2/bot.py`.

## Fail Closed At The Engine Boundary

When the internal policy returns an action that is not legal in the current
state, prefer the lower-risk legal action. In particular, a policy `check` while
facing a bet should become a fold, not a call.

## Safety Caps Must Be Narrow

Broadly weakening top pair or overpair play can erase the same value that makes
the bot profitable. The successful finals patch was not "play scared"; it was
"fold marginal showdown hands only when board texture and opponent pressure
make the stack-off credible."
