# Does any "smart" draft strategy beat ADP in a category snake draft? (I tried to make it, and couldn't)

Short version: in a 9-category head-to-head fantasy basketball snake draft, I ran a
leak-free decomposition of the strategies people argue about — **build-fit**,
**category coverage / punting**, and **reaching** — against a boring baseline: *just
take the best available player by ADP, subject to fielding a legal lineup.*

**Best-available-by-ADP won, in every leak-free form I could test.** I could not
build a version of reaching that beat it. The one real market inefficiency I found is
real — but ADP already prices most of it, and reaching for the rest costs you more
value than it returns.

This repo is the writeup plus the one piece of the rig that's generic enough to share
(the legal-lineup category scorer, clean-room, no data). The study itself ran on
proprietary projections and licensed stat data, so those numbers are reported, not
shipped. Everything below is a real result from that study.

---

## Why I built this

I maintain an NBA fantasy draft assistant. An earlier version of the in-draft
suggester **reached** — it scored each pick as roughly `positional_pressure ×
marginal_category_value` and would happily draft "value" that didn't fit, and it had
**no legal-lineup check**, so by round 8 it was suggesting illegal lineups and
effectively random players. Before rebuilding it, I wanted to actually *measure*
whether reaching earns anything, or whether the honest product is just "rank by ADP
and don't draft yourself into an illegal roster."

So I built a measurement rig and tested the levers one at a time.

## How it's scored (this is the part most takes get wrong)

Two rules the rig enforces that casual analysis skips:

1. **You are scored on your best LEGAL STARTING LINEUP, not your best N players.** The
   lineup is filled by a maximum-cardinality bipartite match (players ↔ starting
   slots, UTIL universal). **A slot you can't fill contributes ZERO.** This is the
   correct way to ask "am I short at center?" — it respects multi-eligibility (an
   SG/SF body, a C who's also PF), which a per-position tally gets wrong.
2. **Category leagues are won on the majority of nine categories, head-to-head** —
   counting cats summed (turnovers: fewer is better), FG%/FT% **attempt-weighted at
   the team level**, ties split. Not total fantasy points. Balance and construction
   matter in a way a points-league mindset doesn't capture.

That scorer is in [`scoring_core.py`](scoring_core.py) (standard library only, no
data, no proprietary imports). [`demo_scoring.py`](demo_scoring.py) runs it on
throwaway synthetic rosters to show a team with elite guards but no center forfeiting
its C slot and cratering. Run it:

```
python demo_scoring.py
```

**Honesty controls used throughout the real study** (so nobody has to take "leak-free"
on faith):

- Every decision input is **pre-season**. Realized actuals appear **only in the final
  grader**, never in a pick. When I violated this by accident, it produced a fake
  winner — see "The error that mattered most" below.
- **Walk-forward** only: train on seasons ≤ S−1, test on S.
- A standing **leak tripwire**: any walk-forward finish correlation ≥ 0.90 is treated
  as "you found a leak for free" → stop and trace, don't celebrate.
- Confidence intervals from a **paired, per-cell sport-variance bootstrap (B=2000)**:
  hold the drafted rosters fixed, resample each player's game log. So a "real" effect
  means it survives the noise of a basketball season, not just a point estimate.

## The baseline: ADP is sharp early and noise by round 3

Before testing any lever, measure what ADP is actually worth per round. Within-round
correlation between ADP order and realized value (2025-26):

| Round | R1 | R2 | R3 | R4 |
|------:|:--:|:--:|:--:|:--:|
| corr(ADP, realized) | 0.76 | 0.52 | **0.22** | 0.02 |

There's a **cliff at round 3** and it never recovers. Between-round value drop:
R1→R2 +3.31, R2→R3 +1.22, and **R3→R4 is −0.24 — it inverts** (round-4 players
out-produced round-3 players). Translation: **ADP genuinely owns rounds 1–2. From
round 3 on, the ADP ordering you'd "reach against" is already mostly noise.** That
matters because it means reaching early (rounds 2–3) is fighting ADP where ADP is
strong, and reaching late is fighting noise with noise.

Also measured: startable depth by position — center is shallowest (~52 startable
bodies) and shooting guard deepest (~97). Being caught short at C is expensive; being
short at SG basically isn't. Real, but it turns out this is *coverage through a
positional lens*, not a separate lever (below).

## Lever 1 — Build fit: no stable round where it beats ADP

Test: each seat plays pure ADP except in round *r*, where it reaches (within an ADP
band) for the player that best advances its emerging build. Effect =
`category_win%(reach at r) − category_win%(pure ADP)`, 12-team frozen-ADP field,
B=2000 CI.

- **No clean crossover.** The effect oscillates sign round to round. The isolated
  "positives" (e.g. R7 +2.8pp, R12 +0.8pp, both real) are flanked by real *negatives*
  (R8 −1.0, R9 −2.4). Reaching far for fit (a wider band) is mostly real-negative.
- **The instrument is validated, not broken:** reaching in round 2 is real-negative
  across every band (−2.2 to −3.0pp) — reaching in the ADP-owned zone genuinely costs
  value, exactly as it should.
- **Root cause:** the "build" you're fitting to, over a roster you assembled by ADP,
  is **unstable** — the argmax build identity flips from punt-FT/3PM to punt-REB/BLK
  to punt-FG to punt-AST across consecutive rounds. **Reaching for fit is chasing a
  moving target.** Fit isn't a lever toward a build you don't actually hold yet.

(The open question I *didn't* resolve: does drafting to a **pre-committed** build —
lock an archetype at pick 1 and draft to it — beat ADP? Different, cleaner test. TBD.)

## Lever 2 — Category coverage: looked like the winner, was reading the answer key

Coverage was the promising one. Weight each category by measured
**irreplaceability** (which cats a position structurally owns — BLK/FG% are truly
center-owned; FT% is surprisingly steep at guards; AST/STL irreplaceability lives at
forwards, not guards), freeze your build around round 4 when ADP goes to noise, and
from there reach to *cover* the categories you can still win. It scored real-positive,
never real-negative at the best freeze point, and replicated in 3 of 4 seasons.

**Then the falsifier caught it.** The coverage value function was computing category
value from `{that season}-regular-season.csv` — the **realized actuals of the season
being scored.** It was quietly picking the highest *realized* producer in each band.
That's a look-ahead leak. When I swapped in genuine pre-season projections instead,
**the edge inverted and died.** So coverage-reaching does not survive draft-time
information — it collapses into the same dead/weak/negative thing build-fit was. That
one leak invalidated a chain of downstream results built on top of it. Painful, but
that's what the control was for.

## Lever 3 — Reaching on a residual signal: still loses

After closing the leak, I built the cleanest reaching test I could. There *is* a real
inefficiency: **ADP misjudges a player's per-game rate, and that misjudgment persists
year over year** (correlation ≈ **+0.44** between a player's ADP-vs-reality residual
one season and the next; it holds up out-of-sample, cross-validated correlation
**+0.345** over ~360 players, positive in all four seasons). This is a legitimate,
forecastable, standing mispricing — last year's residual predicts this year's.

So I let the draft *reach* toward players flagged by last year's residual — fully
leak-free (residual is prior-season, ranking is ADP+tilt, actuals only in the grader).
Result across four seasons, counting rounds where the reach was a real gain vs a real
loss:

| Season | real gains / real losses |
|---|:--:|
| 2021-22 | 2 / 0 (clean but weak) |
| 2022-23 | 3 / 2 (oscillates) |
| 2023-24 | **0 / 5** (chalk year — reaching just hurts) |
| 2025-26 | 3 / 3 (oscillates) |
| **Total** | **8 / 10** |

**More harm than help.** The reason is the whole point: **the persistence signal is
real as a forecast, but ADP already prices most of it. The residual left over is too
small to overcome the ADP value you give up by reaching for it.** Acting on it at the
pick level is net negative.

The correct use of that +0.44 signal is a **small re-rank of ADP** (nudge, don't
reach) — a different mechanism I flagged but haven't tested. But *reaching*, in every
form — fit, coverage, residual-tilt — is dead once you remove look-ahead.

## The error that mattered most

The single most important result in this whole thing is the **coverage leak** above,
because of *how* it was caught. The lever that looked best was best *because* it was
cheating, and the only thing that exposed it was a discipline I'd built in from the
start: a dedicated falsifier that re-ran the "winner" on genuine pre-season
projections and asked whether the edge survived. It didn't.

A few others, for flavor, because being wrong in public is the job:

- I once called coverage "doesn't replicate, don't ship it" off **two** seasons —
  then a third and fourth showed the earlier read was a small-sample whipsaw (n=2 is
  more dangerous than n=1). Retracted.
- I pre-registered a clean hypothesis for *why* one season broke coverage (its actuals
  strayed unusually far from projections). Tested it. It was **exactly backwards** —
  that season was the *lowest*-divergence season. Rejected my own hypothesis.
- An early "the signal is recoverable" verdict was an artifact of a threshold set
  above a negative R². Corrected.
- I once ran the key confirmation test with a *proxy* for the signal instead of the
  exact signal, got a mushy "inconclusive," and had to rerun it properly. The proxy
  was the entire thing being tested.

None of these are in the headline result because they were caught. That's the point.

## What this means if you actually draft

- **Rounds 1–2: just take the best player.** ADP is sharp here; getting cute is
  −EV. This is measured, not vibes.
- **Don't reach.** Not for fit, not to "get your guy," not for a category you're light
  in. In a leak-free test, every reaching mechanism I built lost to best-available.
  The value you skip past is worth more than the fit you gain.
- **Construction is a hard constraint, not a strategy.** You don't need to *reach* for
  a center — you need to not end up unable to *field* one. The legality of your
  starting lineup is the real discipline; "punt builds" mostly reduce to "don't leave a
  category uncontested," and the naive punt/coverage edge people cite tends to
  evaporate (or reverse) once you stop peeking at end-of-season stats.
- **Yes, ADP is exploitable — but not by reaching.** There's a real, persistent
  ADP mispricing (+0.44 year-over-year). The way to use it is a gentle re-rank of your
  board, not blowing draft capital to reach for it.

## A note on auctions — the other half

Snake and auction drafts look like the same game but reward opposite instincts,
and the auction result is the more interesting one, so it's worth saying.

In a snake draft the order is fixed and the lesson is "take the best player
available" — the finding above. An **auction** removes the order: everyone can
bid on everyone, so the question isn't *who's left*, it's *what you can win
cheaply*. I ran the same leak-free style of analysis there, and it surprised me:

**You don't pick a build in an auction — the build picks you.** The right play
is to bid to a player's value and let the roster tell you what it's becoming.
Whichever strong player you happen to win *below* his price becomes your
**anchor**, and your category identity crystallizes around him. Punting a
category isn't a plan you bring to the draft — it *emerges* from the anchor you
land and the value that falls to you.

A large simulation across every seat bore this out cleanly: cluster the
draft-decision states and the winning build identity skews hard by regime. The
early-draft regimes — right when an anchor lands — are overwhelmingly a *single*
identity (close to 90% a **punt-assists** build); the late-draft regime, with
few roster slots left and the budget spent, swings to **punt-FT%/3PM** and
**punt-FG%** builds instead. The build was never declared. It fell out of what
got won, and when.

So the two halves rhyme. In both formats the edge isn't a strategy you impose on
an empty roster — it's disciplined value-taking, and letting the build emerge.
Reach for a pre-committed plan and you leave value (and wins) on the board.

If this is your kind of thing, it came out of the drafting and projection tools
I build at **[resolveresearcher.com](https://resolveresearcher.com)** — that's
where the live models actually run. Always happy to talk shop.

## What's in this repo

- `README.md` — this writeup.
- `scoring_core.py` — clean-room legal-lineup + 9-cat round-robin scorer. Standard
  library only. No data, no third-party sources, no proprietary code.
- `demo_scoring.py` — runs the scorer on invented rosters to show the legal-lineup
  mechanic. Illustration only; it does **not** reproduce any study result.

## What's deliberately NOT in this repo

The study ran on proprietary projections and licensed third-party stat/ADP data, so:

- No projection model, ADP source, or player-level projection/ADP values.
- No third-party datasets of any kind.
- No production draft-assistant code.

The results reported above are from that private study; the scorer is the generic
core, reimplemented clean so anyone can check that *the scoring is honest* and reuse
it on their own data. If you want to reproduce the spirit of the finding, point the
scorer at your own league's rosters and realized stats and A/B two board strategies —
the machinery is all here; only the inputs are yours to bring.

---

*Built while working on the sports models at [resolveresearcher.com](https://resolveresearcher.com). Questions welcome.*
