# Cold Steel Squadron  (build v1.18.1)

(Formerly "Battle Fleet: Pre-Dreadnought"; the repository keeps its old name.)

A turn-based, d20-style naval wargame against the computer or another player online, played on a top-down map of the sea.
Build a fleet (Frigates up to Battleships), fit weapons, deploy, and fight with guns, torpedoes, mines, ramming and
special orders. It runs entirely in the browser: no install, server or internet connection needed (except for Multiplayer).

## Game types (Main Menu > Skirmish)
- **Annihilation** - sink the whole enemy fleet (1,200" x 800" board). Drag the heading compass (or click North/East/South/West) to sail in on any heading;
  the enemy picks its own, so the fleets may meet head-on, at an angle or side-on.
- **Quick Battle** - a small, fast Annihilation: up to 3 ships a side on a 500" x 500" board with at most 2 islands, and
  every ship starts the battle already at its absolute top speed. The enemy never comes in on nearly your heading (no stern chase).
- **Breakthrough** - attackers run VIP ships to an Exit Zone while defenders try to stop them (800" x 800").
- **King of the Hill** - fight over capture zones (100" circles, up to two on the board at once). Before the battle choose
  how many zones (1-5) and how many points each holds (5-30). Each round, the side that outweighs the other in a zone takes
  its winning margin in points; an emptied zone vanishes and the next appears elsewhere. Ends when every zone is empty
  (800" x 800").
- **Shore Bombardment** - shell an enemy harbor (1,400" x 1,000": a harbor town round a bay, no other islands). You attack from the south; the computer defends with ships
  (your fleet minus two, some a class smaller) and six coastal batteries. Your ships come in at top speed. Destroy waterfront buildings worth more than half
  the town's points within 15 rounds. (Playing as the defender, and online play, are coming later.)

## Multiplayer (Main Menu > Multiplayer)
A battle between two players over the internet, through a relay server (see `server/`).
- The relay address is filled in for you (`wss://battle-fleet-relay.dwyer.dev`). The host chooses the battle
  (**Annihilation**, **Quick Battle**, **Breakthrough**, or **King of the Hill** with its number of capture zones and points per zone) and the **time per
  phase** (2, 3 or 4 minutes), clicks **Host Game** and sends the other player the 4-letter code; they type it in and
  click **Join**.
- The host picks the ships, and both fleets get the same ones. Each player fits out their own fleet. In Annihilation
  each then arranges it and chooses a heading on the heading compass (headings within 45° give a contested crossing, except in Quick Battle). In
  Breakthrough the host picks their role (attacker or defender) and the number of VIPs on the fleet screen, the other
  player takes the other role, and the attacker picks the VIPs. In Breakthrough and King of the Hill each player deploys
  by hand, in secret.
- Each phase, both players give their orders at the same time without seeing the other's, then click
  **Orders Completed**. When both have, both fleets' orders are carried out together, with the same dice results on
  both screens. A clock in the top bar counts down the phase; when it runs out, the orders given so far are sent as
  they stand (ships without movement orders hold course at minimum speed). After the Firing results there are 30
  seconds to look before the phase moves on.
- If a player surrenders or leaves, the other wins.

Campaign and Missions appear on the menu as "coming soon".

## How to play
- **Online:** open the GitHub Pages site for this repo (every change merged to `main` is published there within a minute or two).
- **Single file:** the Pages site also hosts `cold-steel-squadron.html` (also still at the old address,
  `battle-fleet-predreadnought.html`), a one-file build with all art and music embedded. Download it and double-click it to play offline, or send it to someone.
- **From a checkout:** double-click `index.html`.

Use a current desktop browser (Chrome, Edge, Firefox or Safari) with a mouse.

Tips: the music starts when a battle begins and has a Music button if your browser blocks autoplay. Right-drag pans the
map and the wheel zooms. The game saves nothing between sessions.

## What is in this repo
- `index.html` - the page markup (menus, panels, dialogs).
- `style.css` - all styling.
- `game.js` - all game logic.
- `assets/` - images and music, referenced from the code as `assets/<name>`.
- `docs/Cold_Steel_Squadron_Rulebook_v1.18.1.pdf` - the Captain's Rulebook, up to date with build v1.18.1.
  Its source (text and figures) is `tools/rulebook/`; rebuild it with `python3 tools/rulebook/make_rulebook.py`.
- `server/` - the multiplayer relay server, with a Docker Compose setup for running it at home (see `server/README.md`).
- `tools/build_single_file.py` - bundles everything above into one self-contained HTML file
  (`python3 tools/build_single_file.py` writes `dist/cold-steel-squadron.html`).
- `CLAUDE.md` - working instructions for Claude Code sessions on this repo.

## Previews
Each pull request gets its own playable preview at `https://<owner>.github.io/<repo>/pr-preview/pr-<number>/`;
a bot comments the link on the PR. Previews are removed when the PR is closed.
