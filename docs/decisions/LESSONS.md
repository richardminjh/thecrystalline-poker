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
