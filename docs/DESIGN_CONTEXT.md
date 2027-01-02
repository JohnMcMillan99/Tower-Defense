# Design context and decision history

This document records the designer's intent, playtest feedback, and the reasons behind decisions, gathered from project conversations between February and December 2026. It supplements `TD3_README.md` (current controls, systems, and architecture) and the git history (what changed).

Baseline: `main` at `a9f0112`, December 27, 2026. Latch readability, conversion, the milestone 1-of-3 draft, and heat cleanup with real EMP / EMI stun are on `main`. The Descending Spike opening Assimilator cap is the active spike on `cursor/spike-assim-cap-d31b`. When sources disagree, the designer's most recent decision wins, and the current code determines what the game actually does. Several early design documents were drafted by AI assistants and include ideas that were later simplified or parked.

## Where the project stands

The designer considers the core game playable and enjoyable. In the October 31, 2026 playtest they said the game "feels and plays great and is working well." The remaining balance work was then adjusted, and all of that work is now on `main`.

The next phase, as stated on December 27, 2026, is to "begin to agentify this thing and feature explore." On the same day the designer chose the first meaning of that: a headless playtest harness as the measurement baseline. In-game AI and an agent play API stay unselected.

## Game identity and core experience

- **Theme:** A rogue-AI / Borg-inspired tower defense roguelite. The designer described it as hardware defending against viruses, assimilation, and corruption. Computer science concepts, especially sorting algorithms, are part of the game's identity.
- **Genre references:** TFT is one of the main inspirations. The designer also welcomed comparisons with Slay the Spire, Balatro, FTL, and Vampire Survivors when discussing architecture and design. Comparisons to other games are useful for discussion; they do not by themselves approve a mechanic.
- **Desired play:** Continuous activity during combat. The player rerolls and manages the shop, places path tiles, places and upgrades towers, merges towers, creates egrems, and manages an ever-expanding path.
- **Pause:** Pause is an Escape-style menu that freezes everything. The player should not be able to keep shopping, placing, or merging while paused. This is why the game uses a live run (`live_always`) rather than a separate, relaxed building phase.
- **Pacing:** The designer wants runs of roughly 50–100 waves. A successful run should take about 20 minutes, and an average run about 12 minutes. Auto-wave timing is the main way to control this. The current implementation is 80 waves. The earlier Circuit Stronghold design targeted 20–45 minutes and is superseded.
- **Structure:** The designer specified three nested levels: save selection / main menu, then run selection, then play. Play is the main state.
- **Persistence:** The long-term idea is persistent upgrades for the player or for a specific Sort Directive. The persistent currency is called **Dilithium** "for now." The Collective shop now sells thirty live patches.

## Terminology

| Term | Meaning |
|---|---|
| Pure | A tower merged from the same lineage. Pure merged towers are immune to latching. |
| Hybrid | A tower merged from different compatible lineages. Stronger, but attracts enemy adaptation and can be latched. Only some combinations are compatible. |
| Egrem | The result of confirming a wrong-tier merge. It costs gold, produces a Nanite Swarm, and disrupts the next wave. It is a deliberate risk/reward tradeoff. The designer sometimes writes "egram." Egrem kills also provide intel and can drop path tiles. |
| Latch / soak | An Assimilator attaches to a base or hybrid tower and builds corruption. During the soak the tower is suppressed. Completing it replaces that tower with a Nanite Swarm. Isolated base and hybrid towers can convert. Pure towers stay immune. Killing the Assimilator mid-soak leaves the original tower. |
| Sort Directive / Compile | The algorithm-inspired rule chosen at the start of a run that orders and groups enemy waves. Compile is the selection screen. |
| Loot bag | The limited shared inventory for path tiles and upgrades. |
| Collective | Persistent upgrades purchased with Dilithium. |
| SPL | Shop Power Level, from an earlier progression idea tied to XP. |

## Design decisions and why they were made

### Towers, merging, and enemy adaptation

- The designer wants players to use a variety of towers, both pure and hybrid, and a variety of tiers. Enemies should evolve and adapt against the towers currently placed, so players keep returning to the shop and keep merging. The exact long-term form of this adaptation was left open.
- On December 29, 2026 the designer chose Assimilators as the main enemy and flagship, and asked to explore moving wave resistance into them. This prototype is on `feature/assimilator-adaptation`. An Assimilator spawns tuned to the board's top lineage. It resists that lineage, takes 50% more damage from the others, and retunes when another lineage has hurt it more by 10% of its max HP. A hybrid carrying the tuned lineage deals normal damage. Other enemies keep 75% of the old swarm-wide resist and speed. Moving adaptation out completely made the early waves clearly easier in bot runs, which conflicted with the wave-6 difficulty the designer likes. `ADAPTATION_CONFIG["mode"]` switches back to the old rule in Dev Tools. Gold, HP, latch, and pure latch immunity stay unchanged.
- Later that day the designer playtested the branch, said the new mechanics were working, and asked to leave balance alone. They asked to hide the mid-screen adaptation popup behind a Dev Tools toggle defaulting off (`ADAPTATION_CONFIG["toast"]`). Round Guide, the ring, damage numbers, and the inspector stay. They also reported a wave-12 stall with many converted Nanite Swarms. The approved fix is a per-wave spawn budget from the swarm's stored tier (`SWARM_SPAWN_CONFIG`): one body every 60 frames until the count is spent, then idle. Conversion copies the lost tower's merge tier. A wrong-tier egrem stores the higher source tier. Two Nanite Swarms cannot merge. Gold and HP stay frozen.
- In September 2026 the designer felt the towers all played too similarly and attributed much of that to tuning and low difficulty. Making towers distinct remains a useful goal for feature exploration.
- On December 29, 2026, after the first full run, the designer approved a tower-identity pass: inspect and placement overlays use the live hit shape, each job gets its own shot FX, slow and stun are marked on the enemy, the inspector and hybrid hover name the live job, Track and DirectionalBeam show aim on the map, and Signal Router listed range matches the adjacent tile it already hits. Damage, fire rate, burst count, slow percent, gold, HP, latch, adaptation, and swarm budget stay frozen. Hybrids still keep one parent job.
- On January 1, 2027, the designer approved a sixth tower, the Interlink Scanner, because debuffing should be its own tower. It is red, deals no damage, and pulses slowly at a fixed rate. Its tier ladder is cumulative, and slow is the last unlock (T4) because the designer considers slow the most game-changing effect. Coverage targets are about 25% of enemies marked at T0 and 100% at T4. Signal Router lost its slow and became a chain relay along the path. Thermal Throttle moved to the Scanner as extra mark duration; the rest of Thermal is unchanged. The Scanner stays out of lineage scoring and has no hybrids. Gold and HP stay frozen. This supersedes earlier notes that Signal Router slows.
- On January 1, 2027, the designer approved five playtest follow-ups. First, EMP Discharge is offered only in mini-boss drafts from wave 15 on (`REWARD_CONFIG["emp_min_wave"]`). A stun cannot be refreshed, and after it ends the enemy is immune for 84 frames (`STUN_CONFIG["immune_frames"]`), which caps EMP and EMI stun at 30% of the time. Gold and HP stay frozen.
- The same day the designer clarified that 0.5x, 1x, and 1.5x scale the entire game clock. Combat, timers, and effects all run on `core/sim_clock.py`, including floating damage numbers. UI input stays at the display rate.
- Later that day the designer said the identity visuals looked good and asked for two side controls. Show tower radius defaults off: unselected radius highlights hide, and selecting a tower still shows that tower's live hit, including the Quantum map outline. On shows every placed tower's live hit. Speed offers 0.5x, 1x, and 1.5x. The previous live loop is 1.5x. 1x is the new default and scales simulation time.
- Upgrades have limited capacity per tower (currently three) to force strategic choices. The designer originally expected to tune this capacity separately for each tower type during balancing.
- Incompatible merges should be clearly marked as incompatible. Affordability should not hide the merge or egrem preview: an earlier bug hid the egrem preview when the player lacked gold, which made egrem creation look broken.
- On January 1, 2027, the designer clarified that egrems are a deliberate risk/reward tradeoff, like a blood pact, and should not be treated as a pure penalty. Their extra enemies generate gold, and egrems generate map tiles for the loot bag. Before conversion, base and hybrid towers slow Assimilators so other towers can kill them. Played well, egrems are a net gain; too many can overwhelm the board on top of the base wave.
- The Thermal Regulator should hit every enemy along its firing line, and its visible beam should extend to the tower's maximum range.
- On January 1, 2027, the designer approved turning Quantum Field Gen into a global sniper, because hitting every enemy at once was hard to balance and show. It fires one heavy shot anywhere every 3 seconds, defaults to Strong, and holds that target. The long cooldown and wasted overkill are its weakness. Quantum Burst Engine fires three lighter shots, Neural Field Generator is unchanged, Inductive Trap refunds cooldown on kills, EMI Filter stuns any survivor, and Nanite Antivirus is blocked. The name, gold, and HP stay unchanged.
- On January 1, 2027, the designer approved a capped Neural ramp and tighter range tables. The old uncapped ramp let one Neural wipe almost any single enemy, and towers covered too much of the map at T1 and T2. The beam now climbs linearly from 1x to 3x over 5 seconds of sim time. Range grows mostly from T3, damage at T1 and T2 is compensated, and the Scanner pulses every 3 seconds from T2 to keep its coverage. The designer also clarified that three different T5 towers carried their first full win. Gold and HP stay frozen.
- On January 1, 2027, the designer approved Split Panel bench cards, selling from the bench, and an auto-merge toggle. Bench selling takes a selection and two clicks on Sell and pays the same 45% refund as the grid. Auto-merge defaults off because merges cost gold, and only pure same-tier merges skip confirmation.
- On January 1, 2027, the designer approved a hybrid stat buff. Four of the five hybrids fell far behind their parents after T1, and a hybrid away from the path was never at risk. From T2 each hybrid deals a share of one parent's damage: about 1.2x at T2 and 1.5x from T3 beside the path, and 0.8x elsewhere, so the reward is tied to latch risk. The global hybrids use lower shares (Neural Field 0.9x, Quantum Burst Engine 0.5x per shot). T1 damage is unchanged to protect the opening, and no merge up a hybrid's ladder lowers damage. Stacked latches soak hybrids at most 2x as fast. Hybrid resistance applies once with only the stronger parent resistance, and hybrids accept either parent's upgrades except EMP Discharge. The old combo tags are retired. Values live in `HYBRID_CONFIG`. Merging both parents' abilities can follow later, one hybrid at a time. Longer Assimilator reach is reserved for rare scenarios such as a late wave or a boss.
- The same day the designer agreed on the direction after hybrids, in this order: a slow high-HP tank and tougher bosses after wave 20, with auras giving mini-bosses and bosses their identity; gentle, announced shifts in enemy composition based on the player's damage style; a fixed choice of behavior-changing paths when merging to a pure T4, with a capstone at T5; and shared traits on T4 and T5 towers only. Global `hp_mult` and gold stay frozen.
- On January 1, 2027, the designer approved building T4 paths. Merging to a pure T4 opens a fixed choice of three paths for that line, in a menu styled like the mini-boss draft. Combat pauses until a path is chosen, and auto-merge stops at the choice. Each path changes how the tower attacks or where it wants to stand and gives something up. Plasma offers Scatter, Lance, and Arc. Neural offers Overload (first called Siege), Hot Swap, and Purge. Thermal, Router, Quantum, and Scanner each have three paths in the same spirit, and all of them work against today's enemies. A T5 keeps its path and adds one capstone; when two T4s have different paths, the player picks the survivor. Hybrids get no paths. Paths live in `core/tower_paths.py`. Gold and HP stay frozen.
- The same day the designer approved shared traits for T4 and T5 towers only, so the opening is untouched. Every path carries one of three traits: Siege, Swarm, or Guard, and each line offers one path per trait. Two placed towers with the same trait unlock one interaction, and a third adds nothing. Siege towers reward focusing the same enemy, Swarm kills blast nearby enemies, and Guard towers slow latching nearby. Traits show in the path menu, the inspector, and a tracker beside the board. They live in `core/path_traits.py`. The core requirement is that each path is best in a different situation: Siege paths against one heavy enemy, Swarm paths against crowds, and Siege paths below a pathless tower in crowds. `tools/path_balance.py` measures this.
- The same day the designer approved a final balance pass on paths. Lance, Blowtorch, and Overclock now deal about 2x a pathless tower's single-target damage at T4 and 2.5x at T5. Executioner gains 40%, and its Overkill capstone became Headhunt, +40% against the enemy with the most max HP on the map. Arc jumps farther and slows harder on bends. Sweep gives about 2x the dense-crowd bonus, Broadcast stays at 90% damage at T5, and Lock-on's capstone marks for +85%. The three trait bonuses were measured in real waves and left unchanged. Global `hp_mult` and gold stay frozen.

### Shop, inventory, and economy

- The shop sells only towers, similar to a TFT-style rotating shop. The older shop that toggled between towers, map tiles, and upgrades was intentionally removed.
- Upgrades and path tiles are rewards. The designer proposed mini-boss rewards roughly every five waves and better boss rewards roughly every twenty, with those intervals stored as tunable variables.
- Inventory is intentionally limited holding space. The designer kept towers on their own bench because putting everything on one bench would make merging and egrem decisions much harder. Later, the designer deliberately combined upgrades and path tiles into one small bag to "limit the pool and force the player to use them," and reduced the tower bench to five slots.
- Loot goes directly into inventory. The designer considered dropping items onto the map for the player to pick up and said they did not love that idea.
- On December 27, 2026 the designer approved a milestone 1-of-3 draft. Mini-boss and boss WaveClear now offer one path tile and two unique upgrades; the player keeps exactly one. There is no skip and no reroll. Auto waits for the pick. A full bag skips the draft and records one miss. Egrem tile drops still go straight into the bag. Gold and HP stay frozen.
- Later on December 27, 2026 the designer approved heat cleanup and chose to make stun real. Towers heat only on actual shots, heat cools, overheat cooldown is not wiped, and upgrade `heat_delta` applies. Cooling Heatsink cools nearby towers. Fire-rate upgrades divide cooldown so +fire rate shoots faster. EMP Discharge stuns enemies in Plasma burst range. EMI Filter stuns fast enemies on hit (any survivor since January 1, 2027). Inductive Trap, Laser Diode Focus, Rectifier Shield, and Nanite Antivirus no longer advertise pull, pierce, debuff block, or +1 gold. Pull, extra pierce, and kill gold stay unimplemented. Bag apply stays free; loot tooltips hide apply cost. Gold and HP stay frozen. Sort disruption stays parked as a later run modifier.
- Later the same day the designer said Descending Spike was too hard because the reverse sort dumped a full wave of Assimilators onto a board with too few towers to occupy them. They approved an opening cap: after reverse-sort and chunk, Descending Spike waves 1–8 may contain at most 2 Assimilators. Extra Assimilators swap with the nearest later non-Assimilator. Wave size and the run pool stay the same. Waves 9+ stay uncapped. Other directives, gold, HP, and latch stay unchanged. `spike_assim_cap` and `spike_assim_cap_waves` are the tunables.
- Later on December 27, 2026 the designer approved a 30-item Dilithium shop. The shop shows 3 offerings. Buying one closes that slot until a fresh run, then that slot refreshes with a new available upgrade. Owned upgrades stay out of the pool. Continue does not refresh a closed slot. Intel patches take the highest starting intel and do not stack. Bought patches apply on the next New Run. Extra bench slots are the S-tier upgrade: Aux Rack costs 330 and Second Rack costs 350, above the other high items. Later expensive items moved up so costs still scale. Gold and HP stay unchanged except the existing Seed Capacitor and Cache Flush patches. The spike cap stays unmerged; this shop sits on that branch.
- The designer has twice reported that the game gives far too much gold, in July and October 2026. In between, they said gold and Dilithium balancing could wait while features were being built. Treat current economy values as provisional.

### Sort Directives and intel

- Every run draws from a common pool of enemies, and each Sort Directive approaches that pool differently. Pre-run modifiers change the pool. The designer sees this as a foundation for many additional layers, including abilities and persistent upgrades.
- Each directive should create a distinct pattern based on how its algorithm behaves, rather than simply sorting enemies by power.
- On January 1, 2027, the designer approved an enemy mix curve (`ENEMY_MIX_CONFIG`). From origin wave 11 the shared pool shifts from light enemies toward Adaptor and Assimilator, and run modifiers multiply those weights. Waves 1–10 keep equal odds. Descending Spike uses half strength. Drone Bubble and Pivot Partition blend their order with origin-wave order after wave 10. Other directives are unchanged.
- Descending Spike still reverse-sorts by power, but the opening is no longer an Assimilator wall. Waves 1–8 keep at most `spike_assim_cap` Assimilators (default 2) so early towers can occupy the latch threats. Other strong enemies fill the rest of those waves.
- The designer wants intel to progressively reveal upcoming waves, somewhat like seeing the next pieces in Tetris, or to show likelihoods because the ordering can change. They specifically suggested tying intel to egrems.
- The original Sort Directive proposal also included mid-run items that disrupt or reorder waves, hidden directives with higher risk and reward, and directive-specific unlocks. These are exploration ideas, not committed features.

### Path tiles and the map

- A core part of the game is that the player builds the path enemies follow. Tiles are a small set of simple shapes that the player rotates and attaches to the end of the path. The path system handles actual directions after placement.
- A longer path gives towers more time to fire and creates more surface for latching. Path tiles are rewards rather than shop purchases.
- The designer initially requested that the map expand by two rows or columns when a tile gets near an edge. In March 2026, after expansion caused rendering bugs, they considered switching to a larger fixed map. The current game still expands the grid, and the October 2026 decision explicitly kept map expansion while locking the camera.
- **Path invariant:** `Game.place_map_tile` appends to the existing `game.path` list. Rebuilding the path from the graph previously emptied it when Loop tiles created cycles. Live enemies use that same path list.
- A valid placement must extend the path enemies actually follow, update the path end, and only then remove the tile from the player's inventory. The green/red placement preview must agree with the actual placement result.

### Latch and assimilation

- Early designs centered on Assimilators attacking hybrid walls, drilling through multiple layers, draining base integrity, or converting towers. The earlier live design used a temporary silence-and-heat soak.
- Pure towers being immune is the intended counterplay.
- Tower takeover and converting a corrupted tower into an egrem were set aside because conversion would overlap with the wrong-tier merge penalty. On December 27, 2026 the designer reopened conversion: a long tunable soak suppresses the tower, and a completed soak replaces it with a Nanite Swarm. Conversion does not spend gold or inject the usual egrem wave noise. Gold and HP stay unchanged.
- Isolated base and hybrid towers next to the path can convert if nothing kills the latched Assimilator in time. Nearby towers can peel that Assimilator. Pure towers stay immune and can help peel.
- Later on December 27, 2026 the designer reviewed that isolated-tower delete and chose to keep conversion of base and hybrid towers. The board and inspector show soak progress, stack count, and suppression.

### Controls and view

- The designer does not want quick click-to-sell. Right-click previously rotated tiles, canceled selections, and sold towers, which caused accidental sales. Selling is now done through the inspector's Sell button.
- The designer requested configurable key bindings for gameplay and menus. New player actions should fit into the named actions in `BINDINGS_CONFIG`.
- The view is a locked, fullscreen board that refits as the map grows. Zoom and panning were tried earlier and caused visual problems; the designer chose a stable view to reduce bugs and deferred camera features to later polish.
- The designer noticed aspect-ratio problems in fullscreen and accepted them for now. They expect to add a setting for fullscreen and roughly four or five common resolutions.
- On December 27, 2026 the designer chose display settings as the next spike. Settings offers Fullscreen plus Desktop, 1280×720, 1600×900, and 1920×1080. Menus and play share the saved mode. The board stays locked, with no zoom or pan. Gold and HP stay frozen.
- HUD layout requested by the designer: the top row is the shop and loot bag in roughly a 5:3 ratio, with the tower bench spanning the row below.
- The stats screen should show a snapshot of towers currently placed on the map, using data the game already tracks, including DPS based on damage dealt in the last round.

## Visual direction

- The eventual look is retro 8-bit pixel art that the designer can create themselves or generate with AI under clear constraints. The current procedural art direction is called Circuit Relics.
- Green and black together identify egrems and enemies.
- White identifies pure towers and brown identifies hybrid towers, both on cards and as indicators on the map.
- Each tower type should also be recognizable on its card through its own symbol and color.
- On January 1, 2027, the designer approved tier numbers on merged map towers and both parent colors inside a hybrid's brown frame. White and brown stay the primary cue. The same look is used on the placement ghost and in the damage panel, where clicking a row outlines that tower on the board.
- On January 1, 2027, the designer approved moving Plasma Capacitor from green to hot pink so green stays with enemies and egrems, brightening Thermal Regulator's orange to separate it from the red Interlink Scanner, and drawing the slow indicator in Scanner red. The other tower colors stay.
- Later that day the designer replaced the Scanner's targeting lines and reticle, which read as a sniper, with an antenna symbol, a sweep across its range, and a red debuff indicator. Plasma got a three-dot symbol and one orb that splits toward its targets. These are visual only; targeting and instant damage are unchanged, and Quantum was left alone.
- Paths should show direction inside the tile rather than filling the entire cell. Effects and overlays must not obscure enemies or the path.
- The designer was happy with the tower visuals. They asked for enemy health bars and names that can be toggled.
- On January 1, 2027, the designer approved a visual refresh for playtesting: draft and loot cards show tile shapes, effects, and fitting towers; the Core panel leads with stats and Start Wave; the Round Guide puts waves before adaptation and keeps the intel fog rules; the path is an inset lane with arrows and IN/CORE markers; range uses one outline; damage numbers and names are thinned; enemies are green and black cyber-bugs. Centering the board and menu changes were put on hold (superseded later that day).
- Later on January 1, 2027, the designer praised that refresh and approved centering the board and overhauling every menu, border, and panel. The look should stay close to the existing visuals and draw on the Borg and the Borg Cube so it feels distinct. The result uses gunmetal plates with angled corners, heavy brackets, broken conduit lines, and layered mechanical hull detail, with an original cube on the main menu (superseded later that day). Blue marked player controls, green the enemy side, and pink Dilithium (superseded later that day). Directive cards show a typical enemy-strength curve from fixed sample seeds, so the live run stays hidden. Tower colors and functionality are unchanged.
- The designer liked that overhaul and asked for follow-ups on January 1, 2027. Player-facing text drops "Borg", and the title avoids "Assimilation". The working title is "Assimilator Defense", set once in `GAME_TITLE` in `config.py`. An original armored machine crawler replaces the cube on the menus, while the hull pattern, board background, and green and grey style stay. In-game panels have a small gap between them. Tower damage stats now dock left of the board and show by default, with the Stats toggle hiding them. Enemy and wave info stay on the right, and the board centers between the two.
- In the same pass the main menu dropped its small label and tagline. The damage dock lists every tower by default, has a Top 10 / All toggle, and grows with its rows until it has to scroll.
- Later on January 1, 2027, the designer asked for the machine theme to cover nearly everything. The hull background fills the whole screen behind the panels, panel interiors carry a faint version of it, and headers, buttons, controls, and menus use green, black, and white. Tower, enemy, and path colors stay, as do gold, red danger and cost cues, amber warnings, and the cyan highlight for a picked damage row.
- Visual fidelity is lower priority than features and function for now. When a proposed roadmap leaned toward visual polish, the designer redirected it toward gameplay.
- On December 27, 2026 the designer asked for HUD readability work: shop tower cards should explain what the tower does on hover, labels should fit inside their boxes instead of being sliced by character count, and HUD boxes should use rounded corners with thicker, darker borders (the rounded corners were superseded by angled corners on January 1, 2027). Pygame has no CSS flex layout, so the live approach is a shared chrome and text kit (`ui/chrome.py`, `ui/text.py`) rather than a full UI-framework rewrite.
- Later the same day the designer said the HUD was still crowded: labels sat about a pixel from borders, the Loot title collided with bag cards, and menus/options overflowed their boxes. Panels now reserve a header row and flow cards, chips, and menu buttons through a small local flex/grid kit (`ui/flex.py`) with shared padding, instead of hardcoded offsets.
- After the tower-identity pass, the designer rejected inspector truncation such as "T..." and "th...". Prefer widening the container or wrapping the full phrase over ellipsis. The right rail is wider so Tower / Enemy / Stats and the upgrade hint can be read in full.

## Playtest feedback on balance

Before the latest balance change, a board with one T4 tower of each type stopped enemies within five or six tiles of a path roughly 50–80 tiles long, and the designer accumulated effectively unlimited gold. They suggested increasing enemy health by about 5–10 times. The response was a flat 6× HP multiplier (`WAVE_CONFIG["hp_mult"]`) and a reduction of kill and wave gold multipliers from 0.5 to 0.18.

On December 27, 2026 the designer playtested this pass and lost three times on wave 6. They called that difficulty good and asked to leave the current gold and HP values in place. A full successful-run playtest is still useful for pacing, but the early-wave difficulty target is confirmed. The README still contains older wording about gold being halved and omits the flat HP multiplier from its HP formula; use `config.py` for actual values.

## How the designer likes to work

- **Stabilize before expanding.** The designer repeatedly asks to simplify and solidify the game before adding major features. Their biggest frustration has been cascading bugs, where one change causes failures elsewhere. In September 2026 they considered moving to Unity for this reason; the project stayed with Python and Pygame and adopted an explicit state machine.
- **Plan interactions ahead of time.** For larger changes, the designer likes to map out how systems affect one another before implementation, then build in small steps and playtest each one.
- **Review at the end of a batch.** A typical cycle is to finish a group of features, review the whole batch, suggest improvements, and then prepare a pull request and merge to `main`.
- **Make nearly everything tunable.** Balance values should be named variables, exposed in Dev Tools on the main menu, so the designer can change sliders, start a run, and feel the result. Dev Tools presets (easy, medium, hard) were requested for this workflow. The original easy preset was the configuration at that time.
- **Care about architecture and efficiency.** The designer evaluates changes from both a gameplay perspective and a computer science perspective. Prefer simplifying systems over adding parallel ones.
- **Avoid half-wired systems.** Invisible or partially connected mechanics have wasted manual QA time. Check that a system is actually reached during normal play before assuming existing code or YAML is active.
- **Automate more testing.** Manual QA is tedious, although the designer considers visual playtesting necessary. In October 2026 they prioritized refining existing features and expanding automated tests.
- **Respect planning-only requests.** When the designer asks to brainstorm or plan, discuss first and wait for approval to implement. Do not edit attached plan files when implementing them.
- **Verify actual changes.** Check the diff and run the game or tests before reporting completion.
- Commit only when asked, and push or merge only when asked.

## Engineering lessons from recurring bugs

- **Shared layout:** Rendering and click handling must use the same rectangles from `ui/layout.py`. Moving visual elements without moving their hitboxes repeatedly caused wrong clicks.
- **Input isolation:** Clicking a UI element must not also act on the map underneath it.
- **Selection state:** After a merge or egrem, clear or update bench selections. Stale selections previously made towers impossible to select.
- **Upgrade compatibility:** Apply upgrades only to towers they are meant for. An incompatible upgrade previously crashed the game.
- **Map expansion:** After expanding in any direction, especially north, verify that the path, enemies, towers, and beams remain visible.
- **Rendering:** `pygame.gfxdraw` requires integer coordinates. A float coordinate crashed the game when several Assimilators latched, even though the latch logic itself worked. Test rendering paths as well as simulation logic.
- **Lifecycle transitions:** Test game over, returning to menus, and starting another run. `App` owns these transitions.
- **Configuration sources:** Live combat tuning is in `config.py`, and Dev Tools mutates those same dictionaries. YAML holds merge trees, traits, and event waves. Some YAML files, including `assimilators.yaml`, `meta_unlocks.yaml`, and `meta_sort.yaml`, are unused by current gameplay.
- **Legacy code:** Start from `main.py`. `legacy/` and `TD3.py` are deprecated.
- **Large modules:** Prefer small, focused modules for new work rather than adding more to `core/game.py` or `ui/renderer.py`.
- **Saves:** Checkpoints are written between waves. Quitting during combat forfeits the run. Mid-combat saving was intentionally excluded.
- **Browser build:** The async main loop exists for pygbag. The browser version had repeated blank-screen problems early on; desktop is the primary development target. Keep web build binaries out of commits.

## Parked or rejected ideas

Parked ideas can be revisited if the designer chooses to reopen them. Their presence in the codebase does not mean they are unfinished regressions.

- Path walls and latching to walls (`BoardManager.initialize_from_map`).
- Cell augments that affect tower combat (`apply_cell_effects_to_tower`).
- Loot replacement UI when the bag is full. A full bag currently loses the drop and records the miss, which reinforces the inventory limit.
- A timed preparation phase (`tft_timer`).
- Audio, custom PNG art, and further visual or browser polish.
- Sort disruption as a later run modifier.
- Interest on gold, drag-to-merge, dedicated boss entities, and separate player-facing difficulty modes.
- A single shared bench for towers and path tiles, and collectible map pickups.
- Porting to Unity or rewriting the game around an entity-component system.

## Known test state and debugging tools

Use the project virtual environment on Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tools/latch_probe.py --chance 1.0
```

For headless runs, set `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`. `App(headless=True, minimal_mode=True)` avoids writing user saves. `tools/sort_harness.py` is available for inspecting Sort Directives. `tools/playtest_harness.py` runs seeded `idle` / `greedy` / `merge` bots and reports wave, seconds, gold, leaks, merges, and latch events. Debug logging is controlled by `DEBUG` in `config.py`; the designer asked to keep logging available behind a toggle.

On December 27, 2026, after the display-settings merge, the test suite had **295 passed and 3 skipped**. The latch conversion branch then had **312 passed and 3 skipped**. The milestone 1-of-3 draft on `main` has **323 passed and 3 skipped**. Heat cleanup on `main` has **337 passed and 3 skipped**. The Descending Spike Assimilator-cap branch has **345 passed and 3 skipped**. The Dilithium shop branch sits on that spike-cap tip and has **366 passed and 3 skipped**. Adaptation tell on `main` has **371 passed and 3 skipped**. This Assimilator-adaptation prototype has **401 passed and 3 skipped**:

- `tests/test_latch.py`: `test_stack_scaling`, `test_latch_progress`, and `test_integrity_drain` are skipped because they cover parked wall behavior.
- Live tower latch is adjacent-only. Killing an Assimilator with current HP unlatches the tower.
- Tower stat tests follow the live merge + YAML lineage formulas, and synergy range is the integer `+1`.
- Continue restore keeps expanded grid size and remaining Sort waves, including egrem noise.
- Nanite Swarm spawners fire during combat only, up to a per-wave budget, then idle until the next wave.

The designer confirmed on December 27, 2026 that the 6× HP / 0.18 gold pass feels right after three wave-6 losses. Leave those values alone unless a later playtest asks for a change. A full successful-run playtest is still outstanding for pacing. Headless bots are a repeatable floor, not a substitute for that playtest.

First harness baseline the same day, PowerSort, seeds 1/7/42, current gold and HP: idle average wave 3.00, greedy 4.33, merge 4.67. Those bots die before a skilled visual run and usually before Assimilators on PowerSort. Some other directives showed latch sticks earlier. Treat the numbers as a floor for later spikes.

`pytest.ini` excludes old manual scripts in `tests/` that open a display.

If latching seems absent during play, check the directive and whether base or hybrid towers are near the path. Power Sort usually waits until later waves. Descending Spike can show Assimilators in wave 1, capped at 2 through wave 8. Pool generation still unlocks Assimilators at origin wave 9. Pure merged towers are immune by design. Enable `LATCH_CONFIG["debug"]` or inspect `game.latch_stats`. After the September rendering fix, the designer said latching worked "to an extent."

## Starting points for feature exploration

The following are options drawn from earlier discussions. Latch conversion, the milestone 1-of-3 draft, and heat cleanup landed on `main`. The Descending Spike opening Assimilator cap is the active spike. Sort disruption stays parked as a later run modifier.

1. **Automated playtesting:** Selected on December 27, 2026 as the first spike. `tools/playtest_harness.py` runs repeatable seeds, directives, and bot strategies and reports survival wave, duration, gold, leaks, merges, and latch events. Later spikes should compare against that baseline. A stronger bot can be added later; do not retune gold or HP to make the current bots survive.
2. **Tower identity:** Selected on December 27, 2026 as the next spike after the harness, then merged to `main`. Neural stays a ramping single-target beam. Plasma bursts a small pack. Thermal keeps the line pierce. Signal Router slows the aimed tile (superseded January 1, 2027 by the chain relay). Quantum chips every enemy on the map (superseded January 1, 2027 by the sniper). Single-target towers use First / Last / Strongest / Assimilator. Default is First. Gold and HP stay frozen. On December 29, 2026 the designer approved a follow-up that makes those live jobs readable: hit-shape overlays, distinct shot FX, debuff marks, job copy, map aim, and Router listed range 1.
3. **Sort Directive depth:** Add more directives, mid-run ways to alter upcoming waves, or persistent upgrades tied to a directive.
4. **Latch readability and stacking:** Selected on December 27, 2026. Readability landed first. The designer then chose conversion: a long soak suppresses the tower, and completion replaces it with a Nanite Swarm. Isolated base and hybrid towers can convert. Pure stays immune. Later the same day the designer kept that conversion. `conversion_frames` is the tunable threshold.
5. **Display settings:** Merged to `main` on December 27, 2026. Settings saves Fullscreen or Desktop / 1280×720 / 1600×900 / 1920×1080. Menus and play share that mode.
6. **Milestone 1-of-3 draft:** Merged to `main` on December 27, 2026. Mini-boss and boss clears offer one path tile and two unique upgrades. The player keeps one. Gold and HP stay frozen.
7. **Heat cleanup:** Merged to `main` on December 27, 2026. Heat and overheat become real, fire-rate upgrades shoot faster, EMP / EMI stun is live, and leftover card text is rewritten. Pull, extra pierce, and kill gold stay out. Gold and HP stay frozen.
8. **Descending Spike Assimilator cap:** Selected on December 27, 2026 after heat landed. Opening waves 1–8 keep at most 2 Assimilators. Other directives, gold, HP, and latch stay unchanged.

When proposing features, explain which player decision changes, how the feature interacts with merging, adaptation, inventory limits, and live combat, and which values should be exposed in Dev Tools.

## Maintaining this document

Update this file when the designer makes or reverses a design decision, gives meaningful playtest feedback, or parks an idea. Record the reason and the date, and mark older decisions as superseded. Leave routine implementation details to commits and `TD3_README.md`.
