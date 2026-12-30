# Saved-world mod mismatches

`Hooks::mod_mismatch` reports changed and removed saved mods, code and content mods alike,
whenever a nonempty saved list exists, changed or unchanged. An empty saved list counts as
absent and fires nothing; newly added mods and `minecraft` are excluded. It fires once per open.

A world records its code mods in `level.dat`'s `fml.LoadingModList` and its content mods in
`sunrise.ContentModList`, beside the namespaces of the mod block states registered when it was
saved (`sunrise.BlockNamespaces`) and the game commit that last saved it
(`sunrise.LastSavedCommit`). Saves record only nonempty lists: an empty code, content or
namespace list is omitted, and a commit marker alone does not create the `sunrise` compound.

`sunrise.Namespaces` lists the ids and the owned namespaces of the mods whose content is loaded,
and the full name of each component a mod registers, which may be in any namespace. When a mod is
gone, or its content doesn't load, what the list had of it goes to `sunrise.AwayNamespaces` and
stays there until it is back. A file that another mod brings for it doesn't make it present. A
world last saved by a build without this list only knows the ids and the block namespaces.
While a namespace is on that list, an item of an entity in the world's files that names something
of it (the item itself, a component, an enchantment) stays as it is written, through any number of
saves. Everything else is read as vanilla reads it, which drops what it doesn't know, and so is
every item in a world that misses no mod. A `/data` write leaves such an item alone when it doesn't
change it; a new one is read as vanilla does.

An entity of the game drops the fields its type doesn't read, as in vanilla, when it is summoned,
written to or loaded. A field named after a mod (`my_mod:level`) stays while that mod is loaded, or
is on the list; and while any mod is on the list, so does every other field the world's files have,
as nothing tells whose it is. An entity type of a mod's own keeps all its fields, and an entity of a
missing mod stays whole. To put data on an entity of the game, use an attachment.

## When a saved mod is missing

A saved mod that is no longer loaded, or a saved block namespace that nothing registers now,
would lose its blocks, and what they hold, for good on the next save. So the world asks before
it opens:

- **Client:** a blocking question lists each missing mod with its saved version and what it
  loses. **Don't Open** is the default (and Escape) and leaves every file as it was.
  **Back Up and Open** zips the whole world into the backups folder first, shows where, and
  opens only once the copy exists; a backup that fails cancels the open and says why.
  **Open Without a Backup** opens at once.
- **Dedicated server:** it refuses to start that world, with one log line per missing mod and a
  last line naming the switch: `--allowMissingMods`, or `allow = true` under `[missing_mods]`
  in `server.toml` (off by default). With the switch it logs the same list as a warning and
  opens.

In that case the hook fires before the world opens, on the side that asks: `HostSide::Client`
in singleplayer, the dedicated server's `HostSide::Server`, with no world loaded yet. An id a
listener resolves is taken off the question, so a migration mod can let the world open without
asking. The open that follows uses this answer and does not fire the hook again. Otherwise the
hook fires on the opening server (the integrated one in singleplayer) before world-state
restoration, after world preparation.

## The event

Versions use the loader's semantic version comparison, padding omitted minor and
patch components with zero; invalid or empty versions compare as exact text.
Mark a migration with `event.mark_resolved("my_mod")`, and inspect earlier
resolutions with `event.was_resolved(id)`, `event.resolver(id)` or
`event.resolved()`.
The first listener to mark an id owns its `resolver` attribution; later listeners
cannot erase or replace that marker. Markers for other ids are allowed.
Differences are logged sorted by mod id, resolved at debug with the resolver and
self/other distinction, unresolved at warn. The event itself cannot be cancelled; only a
missing mod holds the open back, a changed version never does.
The current mod lists are written on the next save, not when this event fires.
