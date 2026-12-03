# Carcassonne
![Carcassonne](https://github.com/Arkadyking/TTSCarcassonne/blob/master/workshop%20splash.jpg)

The game Tabletop Simulator is required to play the mod:

http://store.steampowered.com/app/286160/Tabletop_Simulator/

Workshop item for the Tabletop Simulator mod:

https://steamcommunity.com/sharedfiles/filedetails/?id=2789962232

The mod automates the rules (based on *Carcassonne Annotated Rules v7.4*) for the base game and the expansions, and includes an AI player. Supported languages: English, Dutch, Traditional Chinese, Russian, Japanese.

## Instructions

Install Visual Studio Code: https://code.visualstudio.com/

Install the extension:

https://marketplace.visualstudio.com/items?itemName=rolandostar.tabletopsimulator-lua

Open your git folder in VS Code (File → Open Folder).

Load Carcassonne from the Workshop, create a new save, and load it in TTS.

In VS Code:

Ctrl+Alt+L: Get Lua Scripts

Make some changes

Ctrl+Alt+S: Save And Play

### Building the scripts

The sources are split into many files joined with `#include`. TTS itself does not understand `#include`, so after changing anything in `scripts/` or `tile_data/` rebuild the bundled scripts (Python 3):

```
python merge_scripts.py
```

This writes:

* `merged/global_merged.ttslua` - the Global script (built from `scripts/global.ttslua`)
* `merged/control_panel_page_N.ttslua` - the script of each control panel object (built from `scripts/control_panel_page_N.ttslua` with `control_panel_common` inlined)
* `merged/<name>.xml` - the XML UI of Global and of each control panel page (copied from `xml/` and wrapped in `<!-- include -->` markers, the format TTS stores)

To build a single file: `python merge_scripts.py --entry scripts/control_panel_page_3.ttslua`. Don't edit the files in `merged/` by hand.

To put the built scripts straight into a save: `python write_save.py "<path to TTS save>.json"`. It builds, then writes the Global script and XML and the Lua and XML of all seven control panel pages (including the inactive page states) into the save, keeping a `.bak` copy of the original. Use `--out NEW.json` to write a new file instead.

`write_save.py` is the reliable way to update a game: the VS Code extension pushes only the active control panel page, while the control panel is one object (`45460c`) whose pages 2-7 are TTS states. The script changes only the `LuaScript` / `XmlUI` fields of the save. `--no-build` skips the build (run `merge_scripts.py` first then).

Line numbers in TTS error messages refer to these built files: Global errors count lines in `merged/global_merged.ttslua`, `Control Panel p. N:(line,...)` errors count lines in `merged/control_panel_page_N.ttslua`.

There is no test suite. Besides the build (which fails on an unresolved or circular `#include`), a syntax check of the built scripts is possible with `pip install luaparser` by parsing each `merged/*.ttslua` with `luaparser.ast.parse` (TTS uses MoonSharp, Lua 5.2 syntax). It finds syntax errors only; everything else has to be tested in TTS.

## Recommended optional extentions

GitLens

Lua

Sublime Text Keymap

## Project structure

```
merge_scripts.py     build script (expands #include into merged/)
write_save.py        builds and writes the scripts and XML into a TTS save file
merged/              built scripts and XML that go into TTS (generated, committed with the sources)
scripts/             Lua sources
  global.ttslua                  Global script: constants, global state, includes
  turn_engine.ttslua             hooks, turn states and transitions, players and mini-turns
  tile_supply.ttslua             the tile deck and the tile it leaves behind
  board.ttslua                   tile geometry, figure positions, tile placement rules, last placed tile
  location_markers.ttslua        ghost figures on the legal positions of a held figure
  tts_events.ttslua              TTS entry points (onLoad, onSave, drops, pickups, ...)
  state_machine.ttslua           the core turn phases
  game_logic.ttslua              core rules and scoring
  feature_map_management.ttslua  board model (tileGrid, featureMap, featureList)
  tile_traversal.ttslua          legacy recursive tile traversal
  move_validation.ttslua         validation of tile / figure drops
  hint_markers.ttslua            placement hints
  setup_game.ttslua              "Start Game"
  setup_helpers.ttslua           expansion-agnostic setup helpers
  stats.ttslua                   end-of-game statistics
  ai.ttslua                      AI player
  localization.ttslua            translated strings
  helper_functions.ttslua        generic TTS utilities
  json.ttslua                    third-party JSON (de)serializer
  debug.ttslua                   debug helpers (no built-in entry points)
  expansion_*.ttslua             one module per expansion (see below)
  control_panel_common.ttslua    shared code of the control panel pages
  control_panel_page_N.ttslua    scripts of the control panel objects (pages 1-7)
xml/                 XML UIs (global + control panel pages)
tile_data/           per-tile metadata, one folder per expansion (format: tile_data/README.md)
save_games/          TTS saves of the mod (the newest one reflects the live game)
docs/                rulebooks of the expansions (PDF) and implementation plans
tile_positions.jpg   numbering of positions within a tile
changelog.txt        version history (Steam Workshop format)
CLAUDE.md            notes for working on the code with Claude Code
```

## Code guide

### global.ttslua

This is the main global script. It contains most global variables (including the GUIDs of the objects in the save), plus includes for all other global scripts. They are included layer by layer: utilities, the turn engine, the board, the core rules, the expansions, the AI and finally the entry points. A module only uses the modules included before it.

### turn_engine.ttslua

The lowest layer of the game flow. Core code announces events with `runHooks` / `anyHook` / `foldHooks`, and the expansions (and the AI) subscribe with `addHook`, so the core never calls an expansion by name. It also holds the transitions between the turn phases (`stateMachine`), the handler of each phase (`onState`), `nextState` / `gotoState`, and who is acting (the current player or the player of a mini-turn).

### tile_supply.ttslua

The tile stack: the deck and, once TTS has destroyed the deck, the single tile it left behind (`tileSupply*` functions). Other modules ask it for the stack instead of looking for the deck object themselves.

### board.ttslua

Tile geometry on the table (grid coordinates and world positions, rotation), positions of figures on a tile, the tile placement rules and the tile placed last. Expansions change the placement rules through hooks (`tilePlacementForbidden`, `linkedQuadrants`, ...).

### location_markers.ttslua

The ghost figures shown on the legal positions of a figure that is held. Used by the hints, the move validation and the AI. Expansions adjust the height and rotation of a figure (for example on a bridge) through the `figureStandHeight` / `figureYaw` hooks.

### tts_events.ttslua

Contains all global TTS entry points for the mod. All code begins execution here, with the exception of some events that run on objects (ie. control panels + a couple other objects).

Saving and loading also happen here: each module stores and restores its own data in its `saveData` / `loadData` hooks.

Note that buttons created by this code can provide for additional entry points (which are stored in other files).

### setup_game.ttslua

Contains code related to setting up the game. Basically, everything that happens when you click the "Start Game" button.

### setup_helpers.ttslua

Helper functions for game setup that are generic and are expansion set agnostic.

### game_logic.ttslua

Contains most of the logic that drives the game's rules.

### state_machine.ttslua

Controls the flow of the game by giving each part of a turn a distinct "state". This allows most functions in the game logic to simply call nextState() without needing to know what the next state is. This also allows the game to be restored to this state when loaded from a save file. This file has the handlers of the core phases; each expansion registers the phases it owns (`onState`).

### Expansion modules (expansion_*.ttslua)

Each expansion's rules live in their own module. Public functions of a module share a prefix:

| File | Expansion | Prefix |
| --- | --- | --- |
| expansion_rivers.ttslua | The River, River II, River (Big Box 5), Games Quarterly | `river` |
| expansion_inns_cathedrals.ttslua | Inns & Cathedrals | `InC` |
| expansion_traders_builders.ttslua | Traders & Builders | `TnB` |
| expansion_princess_dragon.ttslua | The Princess & the Dragon | `PnD` |
| expansion_tower.ttslua | The Tower | `tower` |
| expansion_abbey_mayor.ttslua | Abbey & Mayor | `AnM` |
| expansion_count_king_robber.ttslua | Count of Carcassonne, King & Robber Baron | `CoC`, `KnRB` |
| expansion_hills_sheep.ttslua | Hills & Sheep | `HaS` |
| expansion_flier.ttslua | The Flier | `flier` |
| expansion_ferries.ttslua | Ferries | `ferry` |
| expansion_goldmines.ttslua | Gold Mines | `gold` |
| expansion_bcb.ttslua | Bridges, Castles & Bazaars | `BCnB` |
| expansion_mage_witch.ttslua | Mage & Witch | `MnW` |
| expansion_monasteries.ttslua | monastery mini expansions | `monastery` |
| expansion_school.ttslua | The School (teacher) | `school` |

A module plugs into the core at its bottom: `onState` for the turn phases it owns and `addHook` for the events of the core (save/load, score summary, statistics, turn events, scoring, board rules). Functions used only inside the module are private (`local`). `move_validation`, `hint_markers` and `ai` call the modules directly.

### move_validation.ttslua

Contains code related to validating object movement made in the game.

### feature_map_management.ttslua

Contains code related to the feature mapping. Feature mapping relies on a few different sets of global tables, such as tileGrid, featureList, and linkedFeatures. Feature mapping makes the script run faster by storing a condensed aggregated set of data for all of the tiles in play.

*tileGrid* - a 2-dimensional table showing information about the tile + featureMap that exists in a particular x-y coordinate. The middle tile is represented as 17-17 (It's not 0-0 because I had issues serializing a table with negative indexes)

*featureMap* - Contains a map of positions within this grid location to featureNums. The locations are defined here: https://github.com/ArkadyKing/TTSCarcassonne/blob/master/tile_positions.jpg

*featureList* - An aggregated summary of distinct features indexed by featureNum.

*linkedFeatures* - distinct features which maintain some kind of connection to other distinct features are defined here.

Currently, this does not contain *all* of the data necessary for the game's logic, and the script may still need to retrieve some of this data straight from the tile and/or traverse to nearby tiles to retrieve data.

### tile_traversal.ttslua

Contains code which can recursively traverse adjacent tiles and retrieve aggregated data about features spanning multiple tiles.

This code is mostly legacy and is not well-maintained. Most real-time traversals were made obsolete when the feature map was created. Some of these use-cases will eventually be phased out while others (such as re-creating the featureMap when a tile is removed) will require this code long-term.

### hint_markers.ttslua

Contains code related to the hint markers that are shown when picking up a tile or meeple.

### stats.ttslua

Tracks statistics during the game (longest road, largest city, per-player expansion stats) that are shown at the end of the game.

### ai.ttslua

Contains all of the code related to running an AI player.

Warning: This file contains a ton of duplicate code that needs to be cleaned up. If you modify any of the Easy code, you will also need to modify corresponding Hard code until it is refactored.

### localization.ttslua

Contains code and data related to localizing the mod in another language (en-US, nl-NL, zh-TW, ru-RU, ja-JP; Japanese terms follow the Japanese retail editions). Every message shown to players goes through `translate`; a new message needs a key in every language block.

### json.ttslua

Third-party JSON code used for de-serializing save files quicker than the built-in function.

### debug.ttslua

Contains debug code. There are no entry points to this code built into the mod. To execute these functions, you will need to create your own. I personally have an object that I save in my "Saved Objects" that creates buttons for executing them.

### control_panel_x.ttslua

The control panel has 7 pages: 1 - players and starting tiles, 2 - base game and major expansions 1-4, 3 - major expansions 5-10, 4 - Wheel of Fortune and The Catapult, 5 - mini expansions, 6 - micro expansions and promos, 7 - house rules. Each page references control_panel_common.ttslua, which has all common code. Constants needed by both sides (e.g. `NUM_TOWERS_PER_PLAYER`) are duplicated in `global.ttslua` and `control_panel_common.ttslua` and must be kept in sync. The entry points to the code are OnLoad and (in some cases) onPlayerChangedColor.

Note that this code may create buttons which provide additional entry points.

### xml

Contains XML UIs, mainly for the control panel.

### tile_data

Raw metadata used to represent the characteristics of the tile, one file per tile (`tile_data/<expansion>/Card.<guid>.ttslua`), all included from `tile_data/tile_data.ttslua`. For details see: https://github.com/ArkadyKing/TTSCarcassonne/blob/master/tile_data/README.md
