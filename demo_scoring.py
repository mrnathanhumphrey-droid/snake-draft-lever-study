"""
Demo of scoring_core on fully SYNTHETIC rosters — illustration only.

This does NOT reproduce the study or any result. There is no draft, no ADP, and no
real player here. Every "player" is invented to show two things the scorer does that
naive fantasy math misses:

  1. Category leagues are won on the MAJORITY of nine categories, head-to-head.
  2. A team that cannot fill a starting slot forfeits that production to ZERO. Team B
     below drafts a strong roster but NO center-eligible body, so its C slot stays
     empty and it hemorrhages the big-man categories (REB/BLK/FG%) it never covered.

Run: python demo_scoring.py
"""
from scoring_core import Player, LeagueConfig, score_rosters, slots_filled, starting_slots

# A small league: 5 dedicated slots + a guard/forward flex + 2 UTIL. Bench doesn't score.
CFG = LeagueConfig(
    teams=3,
    roster_slots={"PG": 1, "SG": 1, "SF": 1, "PF": 1, "C": 1,
                  "G": 1, "F": 1, "UTIL": 2, "BENCH": 3},
)


def mk(pid, slots, pts, reb, ast, stl, blk, tpm, tov, fgm, fga, ftm, fta):
    return Player(pid=pid, eligible_slots=frozenset(slots), totals={
        "PTS": pts, "REB": reb, "AST": ast, "STL": stl, "BLK": blk, "3PM": tpm,
        "TOV": tov, "FGM": fgm, "FGA": fga, "FTM": ftm, "FTA": fta})


# --- Team A: balanced, includes two real centers. (synthetic totals) ---
team_a = [
    mk(101, {"PG"},       1500, 300, 550, 110, 25, 180, 210, 520, 1150, 300, 360),
    mk(102, {"SG"},       1600, 320, 260, 100, 30, 220, 170, 560, 1200, 260, 300),
    mk(103, {"SF"},       1400, 500, 240,  90, 55, 130, 150, 520, 1080, 260, 330),
    mk(104, {"PF", "C"},  1300, 720, 180,  70, 120, 40, 160, 540,  980, 240, 360),
    mk(105, {"C"},        1200, 800, 150,  55, 160, 10, 170, 560,  920, 200, 340),
    mk(106, {"PG", "SG"}, 1250, 260, 420,  95, 20, 160, 180, 460, 1010, 250, 300),
    mk(107, {"SF", "PF"}, 1150, 460, 190,  80, 60, 110, 130, 470,  940, 210, 280),
    mk(108, {"SG", "SF"}, 1050, 300, 210,  85, 25, 150, 120, 420,  900, 190, 230),
    mk(109, {"PG"},        980, 240, 360,  90, 15, 140, 150, 380,  830, 220, 260),
]

# --- Team B: strong guards/wings but ZERO center-eligible bodies. ---
team_b = [
    mk(201, {"PG"},       1650, 330, 600, 120, 22, 210, 220, 560, 1220, 320, 380),
    mk(202, {"SG"},       1620, 340, 250, 105, 28, 250, 165, 570, 1210, 250, 290),
    mk(203, {"SG", "SF"}, 1480, 420, 300,  95, 35, 190, 155, 540, 1120, 270, 320),
    mk(204, {"SF"},       1400, 500, 230,  88, 50, 150, 145, 520, 1070, 250, 310),
    mk(205, {"PF"},       1350, 650, 200,  75, 85, 90,  150, 530, 1000, 240, 330),  # PF, not C
    mk(206, {"PG", "SG"}, 1300, 270, 440, 100, 18, 180, 175, 480, 1040, 260, 300),
    mk(207, {"SF", "PF"}, 1200, 470, 210,  82, 55, 120, 135, 490,  960, 220, 290),
    mk(208, {"SG"},       1100, 280, 230,  90, 20, 170, 120, 440,  920, 200, 240),
    mk(209, {"PG"},       1000, 250, 380,  92, 14, 150, 150, 400,  860, 230, 270),
]

# --- Team C: balanced control, one center. (synthetic) ---
team_c = [
    mk(301, {"PG"},       1450, 310, 520, 108, 24, 175, 200, 510, 1130, 290, 350),
    mk(302, {"SG"},       1550, 300, 250,  98, 30, 210, 165, 550, 1180, 250, 300),
    mk(303, {"SF"},       1380, 490, 235,  86, 52, 140, 148, 515, 1060, 255, 320),
    mk(304, {"PF"},       1280, 700, 175,  68, 100, 45, 158, 535,  990, 235, 350),
    mk(305, {"C"},        1180, 780, 145,  52, 150, 12, 168, 555,  910, 205, 345),
    mk(306, {"PG", "SG"}, 1220, 255, 410,  93, 19, 155, 178, 455, 1000, 245, 295),
    mk(307, {"SF", "PF"}, 1120, 450, 185,  78, 58, 105, 128, 465,  930, 205, 275),
    mk(308, {"SG", "SF"}, 1030, 295, 205,  83, 24, 145, 118, 415,  890, 185, 225),
    mk(309, {"PG"},        960, 235, 350,  88, 14, 135, 148, 375,  820, 215, 255),
]

rosters = [team_a, team_b, team_c]
labels = ["A (balanced, 2 centers)", "B (guards/wings, NO center)", "C (balanced, 1 center)"]

n_start = len(starting_slots(CFG))
print(f"Starting slots to fill: {n_start}  ({', '.join(starting_slots(CFG))})\n")

for team, lab in zip(rosters, labels):
    print(f"Team {lab}: legal starting slots filled = {slots_filled(team, CFG)} / {n_start}")

wp, filled = score_rosters(rosters, CFG)
print("\n9-cat round-robin category win%:")
for lab, w, f in zip(labels, wp, filled):
    flag = "" if f == n_start else f"  <-- forfeits {n_start - f} slot(s) to ZERO"
    print(f"  Team {lab:<32} {w:.3f}{flag}")

print("\nTakeaway: Team B has arguably the best raw guards/wings, but it never")
print("covered center, so it forfeits a starting slot and loses the big-man")
print("categories outright. Legal-lineup construction is a hard constraint the")
print("scorer enforces — this is exactly what a points-league mindset misses.")
