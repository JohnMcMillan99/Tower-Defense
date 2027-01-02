# Tower Defense 3: Borg Assimilation

A Borg-themed tower defense roguelike. Buy hardware, merge it, grow the path, and survive an 80-wave Sort. The swarm adapts to what you actually placed.

**Theme**: Assimilation and adaptation — towers are network nodes; enemies are drones that learn your board.

**Core verb**: 2-for-1 merge. Same-tier towers combine. Pure lines stay latch-immune; hybrids hit harder and the swarm notices.

---

## Play loop

1. **Main menu** — pick a save slot (profile Dilithium + unlocks persist).
2. **Run select** — New Run, Continue (last WaveClear checkpoint), or Collective shop.
3. **Compile** — pick one of three Sort Directives plus 0–2 modifiers. Fourth Seat and Fifth Seat widen the offer; Safe Seat always includes Power Sort; Compile Reroll allows one reroll.
4. **In-run** — shop towers, merge on the 5-slot bench, place on the grid, spend the 4-slot loot bag (path tiles + upgrades share it). Shop, place, and merge stay legal while enemies are on the map.
5. **WaveClear** — checkpoint. Mini-boss and boss clears open a modal 1-of-3 loot draft. Quit mid-wave forfeits the run. Wave 80 drafts, then victory.

Auto mode chains waves with a 2-second clear beat. Target clock: ~20 minutes to wave 80, typical death around wave 45–50 (~12 minutes).

---

## How to run

Python **3.11+**. Use the project venv (pygame is installed there).

```powershell
cd "c:\Users\Johnm\Tower Defense"
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
python main.py --minimal
python tools/playtest_harness.py
```

Browser (pygbag), from the **parent** of this folder:

```powershell
pygbag "Tower Defense"
```

Then open http://localhost:8000. Web mode scales enemy counts down.

Set `DEBUG = True` in `config.py` to write `debug.log`.

---

## Controls

| Input | Default | Action |
|-------|---------|--------|
| Hover shop / bench / loot card | | Tooltip with role, stats, and cost |
| F / inspector chips | F | Cycle or set tower targeting: First, Last, Strong, Assim |
| Click shop card | | Buy onto the tower bench |
| R / reroll button | R | Refresh the tower shop (3 gold) |
| Click bench tower, then grid | | Place |
| Click two same-tier bench towers | Enter | Merge preview; confirm or egrem (wrong-tier) |
| Inspector Sell | | Sell a placed tower |
| Click bench tower, then Sell twice | | Sell a bench tower; the second click confirms |
| Auto-merge toggle (bench header) | | Pure same-tier merges skip confirmation |
| 1–4 | 1–4 | Select loot-bag slot |
| A / D, right-click, or rotate buttons | A / D | Rotate a selected path tile |
| X or right-click | X | Cancel merge / loot / inspector |
| Selected upgrade + click tower | | Apply (3 upgrades per tower) |
| N / Start wave | N | Start the next wave |
| T / Auto | T | Toggle Auto |
| Range (show tower radius) | | Side toggle. Off hides unselected radius highlights. Selecting a tower still shows that tower's live hit. On shows every placed tower's live hit. |
| 0.5x / 1x / 1.5x | | Side speed control. Default 1x. 1.5x matches the previous live speed. |
| Esc / Menu button | Esc | Pause. Settings remaps keys and sets display |

Defaults live in `BINDINGS_CONFIG`. **Settings** (main menu or pause) remaps keys and chooses Fullscreen or a window size: Desktop, 1280×720, 1600×900, 1920×1080. Bindings save to `saves/bindings.json`; display saves to `saves/display.json`. Menus and play share that mode.

---

## Shipped systems

### Shop, bench, loot

- **5-slot tower shop** only. No T/M/U mode toggle.
- **5-slot tower bench**. Collective Aux Rack and Second Rack each add a bench slot on the next New Run.
- **4-slot shared loot bag** — path tiles and upgrades compete. Wide Bag grows the bag to 5. A full bag refuses the drop and records a miss (`loot_misses`). There is no displace UI. Bag upgrades apply for free; loot tooltips show the card text, not a gold apply cost.
- New Run seeds one Straight tile. Spare Straight seeds two. Mini-boss (every 5) and boss (every 20) open a modal 1-of-3 draft: one path tile and two unique upgrades. Pick exactly one. No skip, no reroll. Auto waits for the pick. A full bag skips the draft and records one miss. Boss upgrade rolls keep the 0.55 wildcard lean. Egrem kills still drop a tile straight into the bag. Dogleg Tile and Loop Permit add those path tiles to the reward pool.
- Starting gold 25, lives 20. Kill and wave gold use `kill_gold_mult` / `wave_bonus_mult` (currently 0.18). Selling from the bench or grid refunds 45% of gold invested.
- **Auto-merge** is off by default and remembered across runs. When on, picking two matching pure towers of the same tier merges them and pays the cost. Hybrids and egrems still confirm. Without enough gold, the normal preview stays up.

### Towers

| Tower | Color | DMG | Range | Fire rate | Fire type | Role |
|-------|-------|-----|-------|-----------|-----------|------|
| Neural Processor | Blue | 14 | 3 | 1 | TargetBeam | Single-target beam. Modes: First / Last / Strong / Assim |
| Plasma Capacitor | Hot pink | 10 | 2 | 4 | Ball | Burst. Hits `plasma_burst_count` ranked enemies |
| Thermal Regulator | Bright orange | 4 | 4 | 2 | DirectionalBeam | Line clearer. Aim the beam |
| Signal Router | Purple | 7 | 2 chain | 2 | Track | Chain relay. Hits every enemy along the path both ways from the aimed adjacent tile |
| Quantum Field Gen | Yellow | 180 | 99 | 120 | Overwatch | Sniper. One heavy shot anywhere. Default: Strong |
| Interlink Scanner | Red | 0 | 3 | 140 | Scan | Debuffer. Marks enemies to take more damage |
| Nanite Swarm | Dark grey | 0 | 0 | 0 | Spawner | Wrong-tier egrem result |

Inspect and placement overlays use the live hit shape: Manhattan diamond, aimed line, or path chain. Shot FX, slow/stun/mark indicators (slow and mark in Scanner red), a splitting Plasma orb, and a Scanner sweep, and inspector job copy make that job readable on the board. Hybrid hover names the job the hybrid actually fires.

**Neural ramp** (`RAMP_CONFIG`, `core/neural.py`) climbs linearly from 1x to 3x over 200 frames and applies to every TargetBeam tower. The beam holds its target. The ramp resets on a kill, a target mode change, a latch, a new wave, or more than 20 frames out of range.

**Range and damage by tier** (`RANGE_CONFIG`, `TIER_DAMAGE_CONFIG`), T0 to T5. Upgrade range bonuses add on top. Tiers above T5 use T5.

| Tower | Range | Damage multiplier |
|-------|-------|-------------------|
| Neural Processor | 3 3 4 5 6 7 | 2.4 3.9 3.6 3 3 3 |
| Plasma Capacitor | 2 3 3 4 5 6 | 1 1.25 1.25 1.1 1 1 |
| Thermal Regulator | 4 5 6 7 8 10 | 1 |
| Signal Router (chain each way) | 2 3 3 4 5 6 | 1 1.2 from T2 |
| Cortex Assimilator | 3 3 4 5 6 7 | 3 |
| Thermal Plasma Core | 3 4 4 5 6 7 | 1 |
| Thermal Router | 4 5 6 7 8 10 | 1 |
| Neural Field Generator | Global | 5 |

**Quantum sniper** (`SNIPER_CONFIG`, `core/sniper.py`) fires every 120 frames at every tier, with the first shot of each wave immediate. Damage per shot from T0 to T5 is 180, 1200, 3600, 10500, 17000, 26000. Strong mode holds its target until it dies or leaks. Quantum Burst Engine hits 3 targets for 40% each. Inductive Trap refunds 40% of the cooldown on a kill, and Nanite Antivirus is blocked.

**Interlink Scanner** (`SCANNER_CONFIG`, `core/scanner.py`) pulses every 140 frames, or 120 from T2, and marks for 160 frames. Effects are cumulative:

| Tier | Targets | Range | Damage taken | Unlock |
|------|---------|-------|--------------|--------|
| T0 | 1 | 3 | +20% | Mark |
| T1 | 2 | 3 | +25% | |
| T2 | 3 | 4 | +30% | Strip half of resistance |
| T3 | 4 | 5 | +30% | Jam: no new latch, 2x retune lead, then 160 frames immune |
| T4 | 6 | 8 | +30% | 25% slow |
| T5+ | 8 | 9 | +30% | |

One mark per enemy; the highest tier wins. The mark and Assimilator weakness use whichever is larger. The Scanner is outside lineage scoring, has no hybrids, and takes only Thermal Throttle (+2s mark) and Multiplex Uplink (+1 target). Bonus damage is credited to the Scanner and ignored for retuning. `python3 -m tools.scanner_coverage` measures mark coverage.

Merge same tier → one stronger tower (merge boost, then purity / hybrid YAML bonuses). Merged towers keep at most 3 upgrades. Wrong-tier confirm is **egrem**: costs gold, leaves a Nanite Swarm, injects noise, and can type-swap the next wave. Nanite Swarm spawners fire a per-wave budget during combat, then idle.

Towers heat only when they actually fire, then cool each combat frame. Hitting max heat adds `overheat_cooldown` on top of fire rate. Upgrade `heat_delta` changes heat per shot. Cooling Heatsink cools nearby towers. `fire_rate` is cooldown frames: +fire rate upgrades divide it, so the tower shoots faster. EMP Discharge stuns enemies in Plasma burst range. EMI Filter stuns any enemy that survives the hit. Pull, extra pierce, debuff block, and kill-gold upgrades are not live.

Pure merge (same lineage) is latch-immune. Hybrid merge is stronger and gives enemies hybrid resist + speed.

From T2 a hybrid fires at its matching parent's rate for a share of that parent's damage (`HYBRID_CONFIG`, `core/hybrids.py`). T1 stats are fixed. Exposed means directly beside the path; every other cell is safe, and a new path tile can expose a safe hybrid.

| Hybrid (parent) | Exposed T2 | Exposed T3+ | Safe |
|---|---|---|---|
| Cortex (Neural), Thermal Plasma Core (Plasma), Thermal Router (Thermal) | 1.2x | 1.5x | 0.8x |
| Neural Field Generator (Neural) | 0.7x | 0.9x | 0.5x |
| Quantum Burst Engine (Quantum, per shot) | 0.45x | 0.5x | 0.3x |

Each merge up a hybrid's ladder raises damage in both states. At every tier, hybrids take hybrid resistance once plus only their strongest parent resistance, accept either parent's upgrades without the synergy bonus (no EMP Discharge or Laser Diode Focus), and stacked latches soak them at most 2x as fast.

Merging to a pure T4 pauses combat and offers three paths (`core/tower_paths.py`). T5 keeps the path and adds a capstone; mismatched T4s choose which path survives. Hybrids have no paths. Each path carries a Siege, Swarm, or Guard trait, and two placed towers sharing one unlock a pair bonus (`core/path_traits.py`).

### Enemies

| Enemy | HP | Speed | First wave | Notes |
|-------|----|-------|------------|-------|
| Drone | 10 | 10 | 1 | Basic |
| Scout | 8 | 6 | 3 | Fast |
| Harvester | 15 | 12 | 5 | Tanky |
| Adaptor | 20 | 8 | 7 | Mid |
| Assimilator | 25 | 10 | 9 | Tunes its shield to your top lineage. Can latch adjacent base/hybrid towers |

HP scales with wave: `HP = base × (1 + (wave-1) × hp_scale_per_wave × difficulty) × hp_mult`. Defaults: `hp_scale_per_wave` 3.5, `hp_mult` 6.0. Mini-boss / boss waves also apply HP and speed mults from `REWARD_CONFIG`.

### Sort Directives

Compile picks the run's wave order **and** a combat hook (`DIRECTIVE_COMBAT` in `config.py`):

| Directive | Wave shape | Combat hook |
|-----------|------------|-------------|
| Power Sort | Weak → strong | Slightly less lineage resist |
| Descending Spike | Hard open. Waves 1–8 keep at most 2 Assimilators | Lineage adapt starts sooner |
| Drone Bubble | Local shuffles | Lower latch chance |
| Assimilation Merge | Mono runs, then mash | Higher latch chance |
| Pivot Partition | Tease, elite, high side | Faster latch fill |
| Priority Extract | Clumps then a pop | Hybrid speed up |
| Resistance Bucket | Type-tagged stretches | Stronger lineage resist |

Round Guide shows intel (Contact → Scan → Tap → Matrix) and the adaptation tell: the lineage Assimilators will be tuned to, their bonus damage from other lines, and what every other enemy resists. The tell wraps in the strip. During combat it keeps this wave's frozen tell and adds a live `Next:` tell for Assimilators from the current grid (`Next: same` if nothing changed). Egrem kills raise intel and can scramble the next forecast.

### Combat depth (live)

- **Adaptation** — Assimilators spawn tuned to your board's top lineage. They resist it and take 50% more damage from the other lines; a hybrid that carries the tuned line deals normal damage. When another line has hurt one more than the tuned line by 10% of its max HP, it retunes. The ring shows the tuned line's tower color, a retune sends out a pulse, and weakness hits show pale numbers with `!`. A one-tower board leaves them untuned. Other enemies resist every lineage and hybrid tag you stacked at 75% of full strength.
- **Adaptation switch** — Dev Tools → Adaptation → `mode`: `assimilator` is the rule above, `swarm` is the older rule where every enemy resists at full strength and Assimilators have no weakness. `toast` is the mid-screen wave-start popup (off by default). Round Guide still shows the tell. `weakness_mult`, `retune_lead`, and `others_share` tune the new rule.
- **Latch** — Assimilators stick to adjacent **towers** (not walls). Distant towers are not latch targets. During the soak the tower is suppressed. A completed soak replaces that tower with a Nanite Swarm. Killing the virus mid-soak unlatches and leaves the tower. Pure merges and egrems are immune. `conversion_frames` sets how long one Assimilator needs. The board and inspector show soak progress and stack count.
- **Nanite Swarm** — converted tiles and wrong-tier egrems spawn a per-wave budget from their stored tier, one body every 60 frames, then idle until the next wave. T0 is 2 bodies, T1 3, T2 4, T3+ 5, plus one extra every 10 waves. T0 spawns Drone or Scout, T1 adds Harvester, T2 Harvester or Adaptor, T3+ Adaptor. Two swarms cannot merge. The inspector shows `Egrem T1 · spawned 4/4` and idle when the budget is spent.
- **View** — locked fitted board. Settings chooses fullscreen or a window size; placing tiles shrinks TILE so the whole path stays on screen, including below the 16px comfort floor if needed. No zoom or pan.
- **Path tiles** — placing a tile lengthens the track (more shots, more latch surface).
- **Milestone spikes** — waves 5/10/15/20… hit harder and open a 1-of-3 loot draft.
- **Heat and stun** — inspector heat is live. Overheat is extra cooldown. EMP Discharge and EMI Filter stun; stunned enemies do not move until the stun expires.

### Screens and saves

- App stack: Main menu → Run select → In-run. Esc pause is an overlay.
- Profile save (`saves/profiles.json`): Dilithium, Collective unlocks, WaveClear checkpoint.
- Checkpoint is a **build** snapshot only (gold, path, expanded grid size, towers, bench, shop, loot, pending milestone draft, remaining Sort waves including egrem noise). Combat is never saved. Mid-wave quit = forfeit.
- Collective (30 live Dilithium patches). The shop shows 3 offerings, cheapest still-available first. Buying one closes that slot until a finished run; Continue does not refresh a closed slot. Owned upgrades stay out of the pool. Bought patches apply on the next New Run. Intel start patches take the highest value and do not stack. Aux Rack costs 330 and Second Rack costs 350. Seed Capacitor (+5 start gold) and Cache Flush (reroll costs 1) stay the only gold-loop patches.

### HUD

Shop (5/8) + loot bag (3/8) over the tower bench. Right rail: CORE (wave, gold, lives, intel), Round Guide stamps, inspector. Hover a shop, bench, or loot card for a tooltip. Panels reserve a header, then cards and menu rows flow through `ui/flex.py` with shared padding. Labels wrap or ellipsize inside their cards through `ui/text.py`; HUD boxes share rounded thicker borders from `ui/chrome.py`. Circuit Relic glyphs are procedural 32×32 (PNG in `assets/glyphs/` overrides). Dev Tools (menus only) expose combat / economy knobs, including heat and stun.

---

## Architecture

```
Tower Defense/
├── main.py                 # pygame + pygbag loop; constructs App
├── config.py               # All live tunables (economy, waves, adapt, latch, intel, clock)
├── core/
│   ├── app.py              # Screen stack, Compile, pause, Collective, save hooks
│   ├── game.py             # Run state
│   ├── economy.py          # Shop, bench, merge, loot bag, egrem
│   ├── wave_manager.py     # Spawn, latch tick, milestones, Auto clock
│   ├── sort_directives.py  # Seven directive restructure() impls
│   ├── sort_orchestrator.py
│   ├── run_setup.py        # Compile offer → RunSetup
│   ├── strategy_analyzer.py
│   ├── save.py / checkpoint.py
│   ├── display.py          # Saved fullscreen / window size
│   ├── collective.py       # Thirty Dilithium patches and 3-slot shop
│   ├── latch_view.py       # Soak / stack / suppress readouts
│   ├── latch_convert.py    # Replace a soaked tower with a Nanite Swarm
│   ├── milestone_draft.py  # WaveClear 1-of-3 loot offers
│   └── board.py            # Latch scan; walls exist in API only
├── models/                 # tower, enemy, assimilator, path_wall
├── ui/                     # layout, renderer, events, glyphs, chrome, flex, text, tooltips, swarm_fx, devtools
├── data/yaml/              # merges, enemies, traits, event waves, unused meta tables
├── map/                    # path_graph, augment_manager (cell effects unwired)
├── tests/
└── tools/                  # latch_probe, sort_harness, playtest_harness
```

Tune combat in `config.py` (and Dev Tools). YAML is for merge trees, traits, and event-wave rosters — not the HP/latch knobs.

---

## Tests

Project venv:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_adaptation.py tests/test_wave_pressure.py tests/test_sort_directives.py tests/test_path_tiles.py tests/test_rewards_economy.py tests/test_slice_d.py tests/test_run_loop.py -q
.\.venv\Scripts\python.exe tools/playtest_harness.py
```

The harness seeds `random` before constructing `Game`, then plays `idle`, `greedy`, or `merge` bots through the live shop / place / merge / loot verbs. Same seed + directive + strategy repeats. It does not change `hp_mult` or gold multipliers. Bot deaths are a measurement floor, not a substitute for a visual playtest.

Do not run `tests/test_runtime.py`, `tests/test_quick_run.py`, or `tests/test_rendering_issue.py` under pytest — they open a display.

---

## Parked (not regressions)

Intentionally out of the current play build:

- Path walls / `initialize_from_map` — latch-to-wall is test-only
- Cell augments / `apply_cell_effects_to_tower` — tags can stamp; they do not change combat
- Loot displace UI — full bag misses
- `tft_timer` prep clock
- Audio, Relic PNGs, pygbag juice
- Settings key rebind and display mode are live; audio is not
- `meta_unlocks.yaml` / `meta_sort.yaml` — not wired; Collective is the thirty live patches
- `assimilators.yaml` — unused; live latch is `LATCH_CONFIG`

Known leftovers (not parked features): display scripts in `tests/` are ignored by pytest (`pytest.ini`).

---

## Dependencies

- Python 3.11+ (3.11.2 used in the project venv)
- pygame 2.0+, PyYAML 6.0+, pytest 7.0+, pygbag 0.9+ (see `requirements.txt`)
