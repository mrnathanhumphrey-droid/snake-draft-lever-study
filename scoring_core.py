"""
Legal-lineup category scorer — the scoring core of the snake-draft study.

This is a clean-room reference implementation of the ONE piece of the rig that is
generic enough to share: given a set of drafted rosters and each player's realized
season totals, it (1) fills each team's best LEGAL starting lineup by bipartite
matching, then (2) plays a full 9-category head-to-head round robin.

It contains NO proprietary code, NO projection/ADP source, and NO third-party data.
You supply your own players and totals. The point of publishing it is that the
scoring is the part people usually get wrong, and getting it right is what the whole
study rests on:

  * A fantasy team is not scored on its best 13 players. It is scored on the best
    LEGAL STARTING LINEUP it can field. A slot you cannot fill (e.g. you drafted no
    center-eligible body) contributes ZERO. That is why positional scarcity is real
    and why "just draft the highest-value player every time" can quietly strand you.
  * Category leagues are won by taking the MAJORITY of categories head-to-head, not
    by total fantasy points. Balance and construction matter in a way points-league
    intuition does not capture.

The lineup fill is a maximum-cardinality bipartite match (Kuhn's augmenting paths):
players on one side, starting slots on the other, an edge if the player is eligible
for the slot (UTIL is universal). This is the correct unit for "am I short at C?" —
it accounts for multi-eligibility (an SG/SF body, a C who is also PF), which a naive
per-position tally gets wrong.

Standard library only. Python 3.9+.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


# ── the 9-category standard set ───────────────────────────────────────────────
# (key, higher_is_better, kind). kind="count" sums season totals; kind="ratio" is
# makes/attempts, aggregated at the TEAM level (not a mean of per-player rates).
STANDARD_9CAT = (
    ("PTS", True,  "count"),
    ("REB", True,  "count"),
    ("AST", True,  "count"),
    ("STL", True,  "count"),
    ("BLK", True,  "count"),
    ("3PM", True,  "count"),
    ("TOV", False, "count"),   # turnovers: fewer is better
    ("FG%", True,  "ratio"),   # team FGM / team FGA
    ("FT%", True,  "ratio"),   # team FTM / team FTA
)

# Season-total keys a player line must provide. Ratio cats are supplied as the
# component makes/attempts so they can be aggregated correctly at the team level.
TOTAL_KEYS = ("PTS", "REB", "AST", "STL", "BLK", "3PM", "TOV",
              "FGM", "FGA", "FTM", "FTA")


@dataclass
class Player:
    pid: int
    eligible_slots: frozenset          # e.g. frozenset({"PG", "SG"})
    totals: dict                       # season totals over TOTAL_KEYS


@dataclass
class LeagueConfig:
    teams: int
    # starting slots and their counts, e.g. {"PG":1,"SG":1,"SF":1,"PF":1,"C":1,
    # "G":1,"F":1,"UTIL":2,"BENCH":3}. Bench-like slots do not score.
    roster_slots: dict
    bench_slot_names: frozenset = field(
        default_factory=lambda: frozenset({"BENCH", "BN", "IR"}))


# ── legal starting lineup (max-cardinality Kuhn match; UTIL universal) ─────────
def starting_slots(cfg: LeagueConfig) -> list[str]:
    """Expand the config into a flat list of startable slot labels (bench excluded)."""
    slots: list[str] = []
    for slot, cnt in cfg.roster_slots.items():
        if slot in cfg.bench_slot_names:
            continue
        slots.extend([slot] * int(cnt))
    return slots


def _eligible(player: Player, slot: str) -> bool:
    # UTIL (and common all-purpose labels) take anyone; otherwise check eligibility.
    if slot in ("UTIL", "UT", "FLEX"):
        return True
    if slot == "G":
        return bool(player.eligible_slots & {"PG", "SG", "G"})
    if slot == "F":
        return bool(player.eligible_slots & {"SF", "PF", "F"})
    return slot in player.eligible_slots


def legal_lineup_ids(players: list[Player], cfg: LeagueConfig) -> list[int]:
    """Best legal starting lineup: max-cardinality bipartite match of players to
    starting slots. Returns the pids that START. Unmatched players sit; unfillable
    slots simply stay empty (their production is absent from the team totals)."""
    slots = starting_slots(cfg)
    match_slot_to_pi = [-1] * len(slots)   # slot index -> player index

    def try_assign(pi: int, seen: set) -> bool:
        for sj in range(len(slots)):
            if sj in seen or not _eligible(players[pi], slots[sj]):
                continue
            seen.add(sj)
            if match_slot_to_pi[sj] == -1 or try_assign(match_slot_to_pi[sj], seen):
                match_slot_to_pi[sj] = pi
                return True
        return False

    for pi in range(len(players)):
        try_assign(pi, set())

    started = {match_slot_to_pi[sj] for sj in range(len(slots)) if match_slot_to_pi[sj] != -1}
    return [players[pi].pid for pi in started]


def slots_filled(players: list[Player], cfg: LeagueConfig) -> int:
    """How many starting slots this roster can legally fill (max cardinality).
    filled < len(starting_slots) means the roster CANNOT field a full lineup."""
    return len(legal_lineup_ids(players, cfg))


# ── 9-cat round robin on realized totals ──────────────────────────────────────
def team_cat_totals(roster_ids: Iterable[int], line_by_id: dict) -> dict:
    """Aggregate the nine category values for a set of (starting) players. Ratio
    cats are attempt-weighted at the team level, which is how category leagues
    actually compute FG%/FT% — never a simple average of per-player percentages."""
    present = [pid for pid in roster_ids if pid in line_by_id]
    out: dict = {}
    for key, _hib, kind in STANDARD_9CAT:
        if kind == "count":
            out[key] = sum(line_by_id[pid].totals[key] for pid in present)
        elif key == "FG%":
            mk = sum(line_by_id[pid].totals["FGM"] for pid in present)
            at = sum(line_by_id[pid].totals["FGA"] for pid in present)
            out[key] = (mk / at) if at > 0 else 0.0
        else:  # FT%
            mk = sum(line_by_id[pid].totals["FTM"] for pid in present)
            at = sum(line_by_id[pid].totals["FTA"] for pid in present)
            out[key] = (mk / at) if at > 0 else 0.0
    return out


def round_robin_win_pct(rosters: list[list[int]], line_by_id: dict) -> list[float]:
    """Every team plays every other in 9-cat H2H. A category is won by the team on
    the better side (TOV: lower); ties split 0.5. Returns each team's category
    win% over the whole round robin (0..1, league mean is ~0.5)."""
    totals = [team_cat_totals(r, line_by_id) for r in rosters]
    k = len(rosters)
    if k < 2:
        return [0.0] * k
    out = []
    for i in range(k):
        wins = 0.0
        for j in range(k):
            if i == j:
                continue
            for key, hib, _ in STANDARD_9CAT:
                a, b = totals[i][key], totals[j][key]
                if a == b:
                    wins += 0.5
                elif (a > b) == hib:
                    wins += 1.0
        out.append(wins / (len(STANDARD_9CAT) * (k - 1)))
    return out


def score_rosters(rosters_of_players: list[list[Player]], cfg: LeagueConfig):
    """Convenience: take full rosters (as Player lists), fill each team's legal
    lineup, and return (per-team win%, per-team #slots-filled). A team whose
    slots_filled is below the number of starting slots is forfeiting production."""
    line_by_id = {p.pid: p for team in rosters_of_players for p in team}
    legal = [legal_lineup_ids(team, cfg) for team in rosters_of_players]
    wp = round_robin_win_pct(legal, line_by_id)
    filled = [len(l) for l in legal]
    return wp, filled
