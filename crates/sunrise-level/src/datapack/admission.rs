//! What makes `RegistryDataLoader` refuse a data load as a whole: a file that is no definition,
//! a tag or a definition that names an entry no pack has, and a registry left empty.
//!
//! It reads the merged view itself, so it sees what a pack's `filter` took away as well as what
//! a pack brings. Nothing is parsed for a kind the packs leave alone.
use super::{DataPacks, VANILLA};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
use sunrise_core::identifier::Identifier;
use sunrise_world::{tag_layers::TagLayers, worldgen::additions::ADD_TO};

/// `RegistryDataLoader.WORLD_REGISTRIES` and `DIMENSION_REGISTRIES`, read once per world open.
const WORLD: [&str; 50] = [
    "dimension_type",
    "worldgen/biome",
    "chat_type",
    "worldgen/carver",
    "worldgen/feature",
    "worldgen/placed_feature",
    "worldgen/structure",
    "worldgen/structure_set",
    "worldgen/processor_list",
    "worldgen/template_pool",
    "worldgen/noise_settings",
    "worldgen/noise",
    "worldgen/density_function",
    "worldgen/material_rule",
    "worldgen/material_condition",
    "worldgen/world_preset",
    "worldgen/flat_level_generator_preset",
    "trim_pattern",
    "trim_material",
    "trial_spawner",
    "wolf_variant",
    "wolf_sound_variant",
    "pig_variant",
    "pig_sound_variant",
    "frog_variant",
    "cat_variant",
    "cat_sound_variant",
    "cow_variant",
    "cow_sound_variant",
    "sulfur_cube_archetype",
    "chicken_variant",
    "chicken_sound_variant",
    "zombie_nautilus_variant",
    "painting_variant",
    "damage_type",
    "worldgen/multi_noise_biome_source_parameter_list",
    "banner_pattern",
    "enchantment",
    "enchantment_provider",
    "jukebox_song",
    "instrument",
    "test_environment",
    "test_instance",
    "dialog",
    "world_clock",
    "timeline",
    "villager_trade",
    "trade_set",
    "decorated_pot_pattern",
    "block_transformer",
];
/// The rest of them: `BLOCK_STATE_PROVIDER`, and the level stems.
const WORLD_LAST: [&str; 2] = ["worldgen/block_state_provider", "dimension"];
/// `RegistryDataLoader.RELOADABLE_REGISTRIES`, read on every `/reload` too.
const RELOADABLE: [&str; 8] = [
    "loot_table",
    "predicate",
    "context_float_provider",
    "context_int_provider",
    "item_modifier",
    "slot_source",
    "advancement",
    "recipe",
];
/// Kinds whose own readers don't report a file that is no definition: the chunk generator's,
/// and those the prepared resources alone feed.
const UNREPORTED: [&str; 29] = [
    "worldgen/carver",
    "worldgen/feature",
    "worldgen/placed_feature",
    "worldgen/structure",
    "worldgen/structure_set",
    "worldgen/processor_list",
    "worldgen/template_pool",
    "worldgen/noise_settings",
    "worldgen/noise",
    "worldgen/density_function",
    "worldgen/material_rule",
    "worldgen/material_condition",
    "worldgen/world_preset",
    "worldgen/flat_level_generator_preset",
    "worldgen/multi_noise_biome_source_parameter_list",
    "worldgen/block_state_provider",
    "trial_spawner",
    "sulfur_cube_archetype",
    "world_clock",
    "timeline",
    "villager_trade",
    "trade_set",
    "decorated_pot_pattern",
    "block_transformer",
    "dimension",
    "context_float_provider",
    "context_int_provider",
    "slot_source",
    "item_modifier",
];

/// How a definition names entries of another registry.
#[derive(Clone, Copy, PartialEq)]
enum Names {
    /// `RegistryFileCodec`: an id, or a definition written in place.
    One,
    /// `HolderSetCodec`: an id, a `#tag`, or a list of ids.
    Set,
}
use Names::{One, Set};

/// The fields of each kind that name other registries' entries. `*` is every value of an object
/// or a list, and `field@a,b` the field of an object of the game's type `a` or `b`: one of another
/// type leaves it unread.
const FIELDS: &[(&str, &str, Names, &str)] = &[
    ("dimension_type", "default_clock", One, "world_clock"),
    ("dimension_type", "timelines", Set, "timeline"),
    ("timeline", "clock", One, "world_clock"),
    (
        "worldgen/placed_feature",
        "feature",
        One,
        "worldgen/feature",
    ),
    ("worldgen/structure", "biomes", Set, "worldgen/biome"),
    (
        "worldgen/structure",
        "start_pool@jigsaw",
        One,
        "worldgen/template_pool",
    ),
    (
        "worldgen/structure_set",
        "structures/*/structure",
        One,
        "worldgen/structure",
    ),
    (
        "worldgen/template_pool",
        "fallback",
        One,
        "worldgen/template_pool",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/processors@single_pool_element,legacy_single_pool_element",
        One,
        "worldgen/processor_list",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/feature@feature_pool_element",
        One,
        "worldgen/placed_feature",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/elements@list_pool_element/*/processors@single_pool_element,legacy_single_pool_element",
        One,
        "worldgen/processor_list",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/elements@list_pool_element/*/feature@feature_pool_element",
        One,
        "worldgen/placed_feature",
    ),
    (
        "worldgen/flat_level_generator_preset",
        "settings/biome",
        One,
        "worldgen/biome",
    ),
    (
        "worldgen/flat_level_generator_preset",
        "settings/structure_overrides",
        Set,
        "worldgen/structure_set",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/type",
        One,
        "dimension_type",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/settings@noise",
        One,
        "worldgen/noise_settings",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/settings@flat/biome",
        One,
        "worldgen/biome",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/settings@flat/structure_overrides",
        Set,
        "worldgen/structure_set",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/biome_source@noise/preset@multi_noise",
        One,
        "worldgen/multi_noise_biome_source_parameter_list",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/biome_source@noise/biome@fixed",
        One,
        "worldgen/biome",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/biome_source@noise/biomes@checkerboard",
        Set,
        "worldgen/biome",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/biome_source@noise/biomes@multi_noise/*/biome",
        One,
        "worldgen/biome",
    ),
    // A level stem's flat settings leave out a biome or a structure set there is none of: they are
    // optional, and the registries they name are complete by then.
    ("dimension", "type", One, "dimension_type"),
    (
        "dimension",
        "generator/settings@noise",
        One,
        "worldgen/noise_settings",
    ),
    (
        "dimension",
        "generator/biome_source@noise/preset@multi_noise",
        One,
        "worldgen/multi_noise_biome_source_parameter_list",
    ),
    (
        "dimension",
        "generator/biome_source@noise/biome@fixed",
        One,
        "worldgen/biome",
    ),
    (
        "dimension",
        "generator/biome_source@noise/biomes@checkerboard",
        Set,
        "worldgen/biome",
    ),
    (
        "dimension",
        "generator/biome_source@noise/biomes@multi_noise/*/biome",
        One,
        "worldgen/biome",
    ),
    ("jukebox_song", "sound_event", One, "sound_event"),
    ("enchantment", "exclusive_set", Set, "enchantment"),
    ("enchantment", "supported_items", Set, "item"),
    ("enchantment", "primary_items", Set, "item"),
    ("trade_set", "trades", Set, "villager_trade"),
    ("villager_trade", "gives/id", One, "item"),
    ("villager_trade", "wants/id", One, "item"),
    ("villager_trade", "additional_wants/id", One, "item"),
    (
        "cat_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "cat_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "chicken_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "chicken_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "cow_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "cow_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "frog_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "frog_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "pig_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "pig_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "wolf_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "wolf_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "zombie_nautilus_variant",
        "spawn_conditions/*/condition/biomes@biome",
        Set,
        "worldgen/biome",
    ),
    (
        "zombie_nautilus_variant",
        "spawn_conditions/*/condition/structures@structure",
        Set,
        "worldgen/structure",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/type",
        One,
        "worldgen/chunk_generator",
    ),
    (
        "worldgen/world_preset",
        "dimensions/*/generator/biome_source@noise/type",
        One,
        "worldgen/biome_source",
    ),
    (
        "dimension",
        "generator/type",
        One,
        "worldgen/chunk_generator",
    ),
    (
        "dimension",
        "generator/biome_source@noise/type",
        One,
        "worldgen/biome_source",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/element_type",
        One,
        "worldgen/structure_pool_element",
    ),
    (
        "worldgen/template_pool",
        "elements/*/element/elements@list_pool_element/*/element_type",
        One,
        "worldgen/structure_pool_element",
    ),
    ("worldgen/carver", "type", One, "worldgen/carver_type"),
    ("worldgen/feature", "type", One, "worldgen/feature_type"),
    ("worldgen/structure", "type", One, "worldgen/structure_type"),
    (
        "worldgen/density_function",
        "type",
        One,
        "worldgen/density_function_type",
    ),
    (
        "worldgen/material_rule",
        "type",
        One,
        "worldgen/material_rule_type",
    ),
    (
        "worldgen/material_condition",
        "type",
        One,
        "worldgen/material_condition_type",
    ),
    (
        "worldgen/block_state_provider",
        "type",
        One,
        "worldgen/block_state_provider_type",
    ),
    // A plain block state.
    ("worldgen/block_state_provider", "id", One, "block"),
    ("advancement", "criteria/*/trigger", One, "trigger_type"),
];

/// The fields no codec of a kind goes without. A kind whose codec depends on its `type` lists
/// those that every type has.
const REQUIRED: &[(&str, &[&str])] = &[
    ("dimension", &["type", "generator"]),
    ("worldgen/carver", &["type"]),
    ("worldgen/feature", &["type"]),
    ("worldgen/placed_feature", &["feature", "placement"]),
    (
        "worldgen/structure",
        &["type", "biomes", "spawn_overrides", "step"],
    ),
    ("worldgen/structure_set", &["placement", "structures"]),
    ("worldgen/processor_list", &["processors"]),
    ("worldgen/template_pool", &["elements", "fallback"]),
    (
        "worldgen/noise_settings",
        &[
            "default_block",
            "default_fluid",
            "disable_mob_generation",
            "legacy_random_source",
            "material_rule",
            "noise",
            "noise_router",
            "sea_level",
            "spawn_target",
        ],
    ),
    ("worldgen/noise", &["base_octave"]),
    ("worldgen/density_function", &["type"]),
    ("worldgen/material_rule", &["type"]),
    ("worldgen/material_condition", &["type"]),
    ("worldgen/world_preset", &["dimensions"]),
    (
        "worldgen/flat_level_generator_preset",
        &["display", "settings"],
    ),
    (
        "worldgen/multi_noise_biome_source_parameter_list",
        &["preset"],
    ),
    (
        "sulfur_cube_archetype",
        &[
            "attribute_modifiers",
            "items",
            "knockback_modifiers",
            "sound_settings",
        ],
    ),
    ("timeline", &["clock"]),
    ("villager_trade", &["gives", "wants"]),
    ("trade_set", &["amount", "trades"]),
    ("decorated_pot_pattern", &["asset_id"]),
    ("context_float_provider", &["type"]),
    ("context_int_provider", &["type"]),
    ("slot_source", &["type"]),
];
/// The same for one `type` of a kind.
const REQUIRED_BY_TYPE: &[(&str, &str, &[&str])] = &[
    (
        "worldgen/structure",
        "minecraft:jigsaw",
        &[
            "start_pool",
            "size",
            "start_height",
            "use_expansion_hack",
            "max_distance_from_center",
        ],
    ),
    (
        "worldgen/block_state_provider",
        "minecraft:weighted",
        &["entries"],
    ),
    (
        "worldgen/feature",
        "minecraft:tree",
        &[
            "below_trunk_provider",
            "decorators",
            "foliage_placer",
            "foliage_provider",
            "minimum_size",
            "trunk_placer",
            "trunk_provider",
        ],
    ),
    (
        "worldgen/feature",
        "minecraft:geode",
        &["blocks", "crack", "invalid_blocks_threshold", "layers"],
    ),
    ("worldgen/feature", "minecraft:bamboo", &["probability"]),
    (
        "worldgen/feature",
        "minecraft:random_selector",
        &["default", "features"],
    ),
    (
        "worldgen/feature",
        "minecraft:netherrack_replace_blobs",
        &["radius", "state", "target"],
    ),
    ("worldgen/feature", "minecraft:overlay", &["features"]),
    ("worldgen/feature", "minecraft:simple_block", &["to_place"]),
    ("recipe", "minecraft:smelting", &["cookingtime"]),
    ("recipe", "minecraft:blasting", &["cookingtime"]),
    ("recipe", "minecraft:smoking", &["cookingtime"]),
    ("recipe", "minecraft:campfire_cooking", &["cookingtime"]),
];

/// What keeps `value` from being the whole file of one of `kind`'s definitions, or none.
fn misshapen(kind: &str, value: &Value) -> Option<String> {
    let whole = match kind {
        "worldgen/density_function" | "context_float_provider" | "context_int_provider" => {
            value.is_number()
        }
        "worldgen/processor_list" | "block_transformer" => value.is_array(),
        _ => false,
    };
    if whole {
        return None;
    }
    let Some(fields) = value.as_object() else {
        return Some(format!("not a definition of minecraft:{kind}"));
    };
    // The other kind of it is a plain block state.
    if kind == "worldgen/block_state_provider"
        && !fields.contains_key("type")
        && !fields.contains_key("id")
    {
        return Some("neither a type nor a block's id".into());
    }
    // `NormalNoise.Parameters`: with modifiers, one for each octave.
    if kind == "worldgen/noise"
        && let Some(modifiers) = fields.get("amplitude_modifiers").and_then(Value::as_array)
        && !modifiers.is_empty()
    {
        let octaves = fields.get("octave_count").map_or(Some(1), Value::as_u64);
        if octaves.is_some_and(|octaves| octaves != modifiers.len() as u64) {
            return Some("not one of amplitude_modifiers for each octave".into());
        }
    }
    // A mod's type may do without the other keys. (A level's `type` is its dimension type.)
    if kind != "dimension" && of_a_mod(fields) {
        return None;
    }
    let of_kind = REQUIRED.iter().filter(|(name, _)| *name == kind);
    let id = fields.get("type").and_then(Value::as_str).and_then(full);
    let of_type = REQUIRED_BY_TYPE
        .iter()
        .filter(|(name, ty, _)| *name == kind && id.as_deref() == Some(*ty));
    let missing = of_kind
        .map(|(_, required)| *required)
        .chain(of_type.map(|(_, _, required)| *required))
        .flatten()
        .find(|name| !fields.contains_key(**name))?;
    Some(format!("no key {missing}"))
}

/// Whether the object is of a `type` that isn't the game's: its fields are that type's own, whatever
/// they are called. The `type` itself is checked. (A level's `type` is its dimension type.)
fn of_a_mod(fields: &serde_json::Map<String, Value>) -> bool {
    ["type", "element_type"]
        .iter()
        .filter_map(|key| fields.get(*key)?.as_str())
        .any(|ty| full(ty).is_some_and(|ty| !ty.starts_with("minecraft:")))
}

/// Whether the object is of the game's type `ty`.
fn is_of(fields: &serde_json::Map<String, Value>, ty: &str) -> bool {
    ["type", "element_type"]
        .iter()
        .filter_map(|key| fields.get(*key)?.as_str())
        .any(|id| id.strip_prefix("minecraft:").unwrap_or(id) == ty)
}

fn visit<'a>(value: &'a Value, path: &str, found: &mut dyn FnMut(&'a Value)) {
    let (step, rest) = path.split_once('/').unwrap_or((path, ""));
    let mut enter = |value| {
        if rest.is_empty() {
            found(value);
        } else {
            visit(value, rest, found);
        }
    };
    match (step, value) {
        ("*", Value::Array(list)) => list.iter().for_each(enter),
        ("*", Value::Object(fields)) => fields.values().for_each(enter),
        (_, Value::Object(values)) => {
            let (step, types) = step.split_once('@').unwrap_or((step, ""));
            if let Some(value) = values.get(step)
                && (types.is_empty() || types.split(',').any(|ty| is_of(values, ty)))
                && (matches!(step, "type" | "generator" | "element_type") || !of_a_mod(values))
            {
                enter(value);
            }
        }
        _ => {}
    }
}

/// An id as it is written, with its namespace; `None` for what no identifier can spell, which
/// the definition's own reader reports.
fn full(id: &str) -> Option<String> {
    Identifier::parse(id).ok().map(|id| id.to_string())
}

/// One kind's names in the view.
#[derive(Default)]
struct Kind {
    /// The admitted entries; `true` for one whose winner a pack gives.
    entries: BTreeMap<String, bool>, // LOOKUP
    /// The tags with a file; `true` for one a pack has a part in.
    tags: BTreeMap<String, bool>, // LOOKUP
    /// The tags that bind, once asked for.
    bound: Option<BTreeSet<String>>, // LOOKUP
    /// Whether the packs took an entry or a tag of the game's away.
    reduced: bool,
}

struct View<'a> {
    data: &'a DataPacks,
    kinds: BTreeMap<&'static str, Kind>, // LOOKUP
    known: &'a dyn Fn(&str, &str) -> Option<bool>,
}

impl View<'_> {
    fn has(&self, kind: &str, id: &str) -> bool {
        self.kinds
            .get(kind)
            .is_some_and(|kind| kind.entries.contains_key(id))
            || (self.known)(kind, id) != Some(false)
    }

    /// Puts the files of one tag on `layers`, a `replace` dropping what is below it.
    fn stack(&self, layers: &mut TagLayers, kind: &str, tag: &str) {
        let (namespace, path) = tag.split_once(':').unwrap_or(("minecraft", tag));
        if let Ok(id) = Identifier::from_parts(namespace, &format!("tags/{kind}/{path}.json")) {
            for (layer, file) in self.data.stack(&id) {
                // One that can't be read is logged and left out where the tags load.
                if let Some(mut file) = file
                    .read()
                    .ok()
                    .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
                {
                    // The content build drops what a mod's tag names and nobody has, with a warning.
                    if of_mods(layer)
                        && let Some(values) = file.get_mut("values").and_then(Value::as_array_mut)
                    {
                        // ORDER-FREE: a list, kept in its order
                        values.retain(|entry| {
                            sunrise_world::tag_layers::entry_id(entry)
                                .filter(|id| !id.starts_with('#'))
                                .and_then(full)
                                .is_none_or(|id| self.has(kind, &id))
                        });
                    }
                    let _ = layers.push_file(file);
                }
            }
        }
    }

    fn binds(&mut self, kind: &'static str, tag: &str) -> bool {
        if self.kinds.get(kind).is_none_or(|kind| kind.bound.is_none()) {
            let mut raw = sunrise_world::tag_layers::convention::layers(kind);
            let named = self.kinds.get(kind).into_iter();
            // ORDER-FREE: sorted keys
            for tag in named.flat_map(|kind| kind.tags.keys()) {
                self.stack(raw.entry(tag.clone()).or_default(), kind, tag);
            }
            // ORDER-FREE: collected into sorted set
            let bound = TagLayers::bind(kind, &raw, |id| self.has(kind, id)).into_keys();
            self.kinds.entry(kind).or_default().bound = Some(bound.collect());
        }
        self.kinds[kind]
            .bound
            .as_ref()
            .is_some_and(|bound| bound.contains(tag))
    }
}

/// Whether the layer is a mod's: the packs of the world are `file/...`.
fn of_mods(layer: &str) -> bool {
    layer != VANILLA && !layer.starts_with("file/")
}

/// The reasons to refuse the packs of the world, or none. What only the installed mods' own files
/// bring about refuses no world: it is logged with the mods that have the file.
pub fn refusals(
    data: &DataPacks,
    reload: bool,
    allows: impl Fn(&Value, &str, &str) -> bool,
    known: &dyn Fn(&str, &str) -> Option<bool>,
) -> Vec<String> {
    let mut refused = reasons(data, reload, &allows, known);
    if refused.is_empty() || !data.layers.iter().any(|(id, _)| of_mods(id)) {
        return refused;
    }
    let packs: BTreeSet<String> = // LOOKUP
        reasons(&data.without(of_mods), reload, &allows, known)
            .into_iter()
            .collect();
    refused.retain(|reason| {
        let pack = packs.contains(reason);
        if !pack {
            let owners = reason
                .split_once(": ")
                .and_then(|(name, _)| data.owners.get(name));
            let mods: Vec<&str> = owners
                .into_iter()
                .flatten()
                .map(|&layer| data.layers[layer].0.as_str())
                .filter(|layer| of_mods(layer))
                .collect();
            let by = if mods.is_empty() {
                "an installed mod".to_owned()
            } else {
                mods.join(", ")
            };
            log::warn!("Mod data that does not load, from {by}: {reason}");
        }
        pack
    });
    refused
}

/// The reasons `RegistryDataLoader` would refuse the packs of `data` for, or none. `reload` reads
/// the reloadable registries alone, as `/reload` does. `allows` is a file's load conditions, and
/// `known` whether an entry comes from no file: the built-in registries' and what mods register do,
/// and `None` is a name that may be a mod's, which nothing lists. It is let through with a warning.
fn reasons(
    data: &DataPacks,
    reload: bool,
    allows: &dyn Fn(&Value, &str, &str) -> bool,
    known: &dyn Fn(&str, &str) -> Option<bool>,
) -> Vec<String> {
    let Some(vanilla) = data.layers.iter().position(|(id, _)| id == VANILLA) else {
        return Vec::new();
    };
    // ORDER-FREE: any() is order-free
    if data.hidden.is_empty()
        && !data
            .owners
            .values()
            .any(|owners| owners.iter().any(|&layer| layer != vanilla))
    {
        return Vec::new();
    }
    let read: Vec<&'static str> = if reload {
        RELOADABLE.to_vec()
    } else {
        WORLD
            .into_iter()
            .chain(WORLD_LAST)
            .chain(RELOADABLE)
            .collect()
    };
    let named: BTreeSet<&'static str> = read // LOOKUP
        .iter()
        .copied()
        .chain(FIELDS.iter().map(|(_, _, _, target)| *target))
        .collect();
    let mut view = View {
        data,
        kinds: named.iter().map(|kind| (*kind, Kind::default())).collect(), // ORDER-FREE: sorted keys
        known,
    };
    // `<kind>`, whether it is a tag, and the id of a file name.
    let place = |name: &str| -> Option<(&'static str, bool, String)> {
        let (namespace, path) = name.strip_prefix("data/")?.split_once('/')?;
        let path = path.strip_suffix(".json")?;
        let (tag, path) = match path.strip_prefix("tags/") {
            Some(path) => (true, path),
            None => (false, path),
        };
        let mut split = path.find('/')?;
        if &path[..split] == "worldgen" {
            split += 1 + path[split + 1..].find('/')?;
        }
        let kind = named.get(&path[..split]).copied()?;
        let id = Identifier::from_parts(namespace, &path[split + 1..]).ok()?;
        Some((kind, tag, id.to_string()))
    };
    // ORDER-FREE: keyed inserts only
    for (name, owners) in &data.owners {
        let Some((kind, tag, id)) = place(name) else {
            continue;
        };
        let kind = view.kinds.get_mut(kind).expect("a named kind");
        if tag {
            let packs = owners.iter().any(|&layer| layer != vanilla);
            kind.tags.insert(id, packs);
        } else {
            let pack = owners.last().is_some_and(|&layer| layer != vanilla);
            kind.entries.insert(id, pack);
        }
    }
    // ORDER-FREE: sets a flag
    for name in &data.hidden {
        if let Some((kind, tag, id)) = place(name) {
            let kind = view.kinds.get_mut(kind).expect("a named kind");
            kind.reduced |= !if tag {
                kind.tags.contains_key(&id)
            } else {
                kind.entries.contains_key(&id)
            };
        }
    }

    let mut refused = Vec::new();
    let file = |kind: &str, id: &str| {
        let (namespace, path) = id.split_once(':').unwrap_or(("minecraft", id));
        format!("data/{namespace}/{kind}/{path}.json")
    };
    let by_mod = |name: &str| {
        let winner = data.owners.get(name).and_then(|owners| owners.last());
        winner.is_some_and(|&layer| of_mods(&data.layers[layer].0))
    };
    let mut values: BTreeMap<&'static str, BTreeMap<String, Value>> = BTreeMap::new(); // LOOKUP
    for &kind in &read {
        let wanted: Vec<String> = view.kinds[kind]
            .entries
            .iter() // ORDER-FREE: sorted keys
            .filter(|(_, pack)| **pack)
            .map(|(id, _)| id.clone())
            .collect();
        for id in wanted {
            let name = file(kind, &id);
            let value = data
                .source
                .read(&name)
                .map_err(|error| error.to_string())
                .and_then(|bytes| {
                    serde_json::from_slice::<Value>(&bytes).map_err(|error| error.to_string())
                });
            let value = match value {
                Ok(value) if !allows(&value, kind, &id) => {
                    let kind = view.kinds.get_mut(kind).expect("a named kind");
                    kind.entries.remove(&id);
                    kind.reduced = true;
                    continue;
                }
                value => value.map(sunrise_world::conditions::into_payload),
            };
            match value {
                // A mod's entries for another definition: they define none themselves.
                Ok(value) if value.get(ADD_TO).is_some() && by_mod(&name) => {
                    let kind = view.kinds.get_mut(kind).expect("a named kind");
                    kind.entries.remove(&id);
                }
                Ok(value) => match misshapen(kind, &value) {
                    // The recipes' reader takes the time a cooking recipe of a mod leaves out.
                    Some(error)
                        if UNREPORTED.contains(&kind) || kind == "recipe" && value.is_object() =>
                    {
                        refused.push(format!("{name}: {error}"));
                    }
                    // Its own reader names the error.
                    Some(_) => {}
                    None => {
                        values.entry(kind).or_default().insert(id, value);
                    }
                },
                Err(error) if UNREPORTED.contains(&kind) => {
                    refused.push(format!("{name}: {error}"));
                }
                Err(_) => {}
            }
        }
    }

    // A tag asks its registry for a holder of every entry it needs, and a holder that no file
    // gives a value to can't be frozen. A `#tag` it needs only makes the tag itself be left out.
    for &kind in &read {
        let asked: Vec<String> = view.kinds[kind]
            .tags
            .iter() // ORDER-FREE: sorted keys
            .filter(|(_, pack)| **pack || view.kinds[kind].reduced)
            .map(|(tag, _)| tag.clone())
            .collect();
        for tag in asked {
            let mut layers = TagLayers::default();
            view.stack(&mut layers, kind, &tag);
            for id in layers.required_entries() {
                if !view.has(kind, id) {
                    refused.push(format!(
                        "{}: unbound value {id} in registry minecraft:{kind}",
                        file(&format!("tags/{kind}"), &tag)
                    ));
                }
            }
        }
    }

    for &(kind, path, names, target) in FIELDS.iter().filter(|(kind, ..)| read.contains(kind)) {
        // The game's own definitions name only what the game has: they matter once a pack took
        // some of it away, or put its own files into one of its tags.
        let every = view.kinds[target].reduced
            // ORDER-FREE: any() is order-free
            || (names == Set && view.kinds[target].tags.values().any(|pack| *pack));
        let mut own = BTreeMap::new(); // LOOKUP
        if every {
            // ORDER-FREE: keyed inserts only
            for (id, _) in view.kinds[kind].entries.iter().filter(|(_, pack)| !**pack) {
                if let Some(value) = data
                    .source
                    .read(&file(kind, id))
                    .ok()
                    .and_then(|bytes| serde_json::from_slice(&bytes).ok())
                {
                    own.insert(id.clone(), value);
                }
            }
        }
        let mut wanted = Vec::new();
        // ORDER-FREE: sorted keys
        for (id, value) in values.get(kind).into_iter().flatten().chain(&own) {
            // With both keys it is read both ways, and one of them is enough.
            if kind == "worldgen/block_state_provider"
                && value.get("id").is_some()
                && value.get("type").is_some()
            {
                continue;
            }
            visit(value, path, &mut |value| match (names, value) {
                (_, Value::String(name)) => wanted.push((id.clone(), name.clone())),
                (Set, Value::Array(list)) => wanted.extend(
                    list.iter()
                        .filter_map(Value::as_str)
                        .map(|name| (id.clone(), name.to_owned())),
                ),
                _ => {}
            });
        }
        for (id, name) in wanted {
            let bound = match name.strip_prefix('#') {
                Some(tag) if names == Set => full(tag).is_none_or(|tag| view.binds(target, &tag)),
                Some(_) => true,
                None => full(&name).is_none_or(|name| {
                    if !view.kinds[target].entries.contains_key(&name)
                        && known(target, &name).is_none()
                    {
                        log::warn!(
                            "{}: no list has {name} of minecraft:{target}; it works only if a mod has it",
                            file(kind, &id)
                        );
                    }
                    view.has(target, &name)
                }),
            };
            if !bound {
                refused.push(format!(
                    "{}: unbound value {name} in registry minecraft:{target}",
                    file(kind, &id)
                ));
            }
        }
    }

    // Every file of this type is one and the same recipe, and a registry takes a value once.
    let repairs = |value: &Value| {
        value["type"].as_str().and_then(full).as_deref()
            == Some("minecraft:crafting_special_repairitem")
    };
    let recipes = values.get("recipe").into_iter().flatten(); // ORDER-FREE: sorted keys
    let fixers: Vec<&String> = recipes
        .filter(|(_, value)| repairs(value))
        .map(|(id, _)| id)
        .collect();
    if !fixers.is_empty() {
        let games = view.kinds["recipe"].entries.iter(); // ORDER-FREE: any() is order-free
        let again = fixers.len() > 1
            || games.filter(|(_, pack)| !**pack).any(|(id, _)| {
                let bytes = data.source.read(&file("recipe", id)).ok();
                bytes.is_some_and(|bytes| {
                    serde_json::from_slice(&bytes).is_ok_and(|value| repairs(&value))
                })
            });
        if again {
            refused.extend(fixers.into_iter().map(|id| {
                format!(
                    "{}: another recipe is a crafting_special_repairitem",
                    file("recipe", id)
                )
            }));
        }
    }

    // `Timeline.validateRegistry`: no two timelines of a clock have the same marker.
    if let Some(packs) = values.get("timeline") {
        let games = view.kinds["timeline"].entries.iter(); // ORDER-FREE: collected into a sorted map
        let mut all: BTreeMap<&String, Value> = games // LOOKUP
            .filter(|(_, pack)| !**pack)
            .filter_map(|(id, _)| {
                let bytes = data.source.read(&file("timeline", id)).ok()?;
                Some((id, serde_json::from_slice(&bytes).ok()?))
            })
            .collect();
        all.extend(packs.iter().map(|(id, value)| (id, value.clone()))); // ORDER-FREE: sorted keys
        let mut seen = BTreeSet::new(); // LOOKUP
        // ORDER-FREE: sorted keys
        for (id, value) in &all {
            let clock = value["clock"].as_str().and_then(full);
            for marker in value["time_markers"].as_object().into_iter().flatten() {
                let marker = full(marker.0);
                if !seen.insert((clock.clone(), marker.clone())) {
                    refused.push(format!(
                        "{}: another timeline has the marker {}",
                        file("timeline", id),
                        marker.unwrap_or_default()
                    ));
                }
            }
        }
    }

    // `RegistryValidator.nonEmpty`; the other kinds with it are checked where they decode.
    // A reload reads no registry of the world's.
    let paintings = view.kinds.get("painting_variant");
    if !reload && paintings.is_some_and(|kind| kind.reduced && kind.entries.is_empty()) {
        refused.push("registry minecraft:painting_variant must not be empty".into());
    }
    refused
}

#[cfg(test)]
mod tests {
    use super::super::{DataPack, ResourceSource, filter_of};
    use super::*;

    fn pack(id: &str, files: &[(&str, &str)]) -> DataPack {
        use crate::resource_source::Resource;
        let files = files.iter().map(|(name, text)| {
            let bytes = Resource::bytes(text.as_bytes().to_vec());
            (format!("data/{name}.json"), bytes)
        });
        DataPack::from_source(id.into(), ResourceSource::indexed(files.collect()))
    }

    fn game() -> DataPack {
        pack(
            "vanilla",
            &[
                ("minecraft/painting_variant/a", "{}"),
                (
                    "minecraft/timeline/day",
                    r#"{"clock":"overworld","time_markers":{"minecraft:noon":{}}}"#,
                ),
                ("minecraft/world_clock/overworld", "{}"),
                (
                    "minecraft/dimension_type/overworld",
                    r##"{"timelines":"#minecraft:all"}"##,
                ),
                (
                    "minecraft/tags/timeline/all",
                    r#"{"values":["minecraft:day"]}"#,
                ),
                ("minecraft/tags/recipe/all", r#"{"values":[]}"#),
                (
                    "minecraft/recipe/repair_item",
                    r#"{"type":"minecraft:crafting_special_repairitem"}"#,
                ),
            ],
        )
    }

    fn refused(reload: bool, files: &[(&str, &str)]) -> Vec<String> {
        let data = DataPacks::new(&[&game(), &pack("file/a", files)]);
        refusals(
            &data,
            reload,
            |value, _, _| value["off"].is_null(),
            &|kind, id| match (kind, id) {
                ("trigger_type", _) => None,
                ("item", "minecraft:stick") | ("block", "minecraft:stone") => Some(true),
                (
                    "worldgen/chunk_generator"
                    | "worldgen/structure_pool_element"
                    | "worldgen/feature_type",
                    id,
                ) => Some(id != "test:none"),
                _ => Some(false),
            },
        )
    }

    #[test]
    fn a_tag_or_a_definition_that_names_a_missing_entry_is_refused() {
        assert!(refused(false, &[]).is_empty());
        for (file, text) in [
            ("test/tags/timeline/a", r#"{"values":["test:none"]}"#),
            ("test/tags/recipe/a", r#"{"values":["test:none"]}"#),
            ("test/worldgen/structure/a", "true"),
            ("test/trade_set/a", r#"{"trades":[]}"#),
            ("test/worldgen/feature/a", r#"{"type":"test:none"}"#),
            (
                "test/worldgen/block_state_provider/a",
                r#"{"type":"weighted"}"#,
            ),
            ("test/item_modifier/a", "[]"),
            ("test/worldgen/feature/a", r#"{"type":"tree"}"#),
            ("test/recipe/a", r#"{"type":"smelting"}"#),
            ("test/recipe/a", r#"{"type":"crafting_special_repairitem"}"#),
            (
                "test/dimension/a",
                r#"{"type":"overworld","generator":{"type":"test:none"}}"#,
            ),
            (
                "test/worldgen/template_pool/a",
                r#"{"fallback":"test:a","elements":[{"element":{"element_type":"test:none"}}]}"#,
            ),
            (
                "test/worldgen/noise/a",
                r#"{"base_octave":-3,"amplitude_modifiers":[1,0]}"#,
            ),
            (
                "test/timeline/a",
                r#"{"clock":"overworld","time_markers":{"noon":{}}}"#,
            ),
            ("test/worldgen/block_state_provider/a", r#""stone""#),
            (
                "test/worldgen/block_state_provider/a",
                r#"{"id":"test:none"}"#,
            ),
            // Only a mod's file adds to another definition.
            (
                "test/worldgen/template_pool/a",
                r#"{"sunrise:add_to":"test:b","elements":[]}"#,
            ),
            ("test/worldgen/structure/a", "{"),
            (
                "test/timeline/a",
                r#"{"clock":"test:none","period_ticks":1,"tracks":{}}"#,
            ),
            ("test/dimension_type/a", r##"{"timelines":"#test:none"}"##),
            ("test/trade_set/a", r#"{"amount":1,"trades":["test:none"]}"#),
            (
                "test/villager_trade/a",
                r#"{"gives":{"id":"none"},"wants":{"id":"stick"}}"#,
            ),
            ("test/jukebox_song/a", r#"{"sound_event":"test:none"}"#),
            // The game's own timeline tag is gone with its last entry.
            (
                "minecraft/tags/timeline/all",
                r##"{"values":["#test:none"]}"##,
            ),
            ("minecraft/timeline/day", r#"{"off":1}"#),
        ] {
            assert!(!refused(false, &[(file, text)]).is_empty(), "{file} {text}");
        }
        for (file, text) in [
            (
                "test/tags/timeline/a",
                r#"{"values":["day",{"id":"test:none","required":false}]}"#,
            ),
            ("test/tags/timeline/a", r##"{"values":["#test:none"]}"##),
            ("test/tags/timeline/a", r#"{"values":3}"#),
            ("test/tags/item/a", r#"{"values":["test:none"]}"#),
            ("test/worldgen/density_function/a", "1.0"),
            ("test/block_transformer/a", "[]"),
            ("test/recipe/a", r#"{"type":"sample:smelting"}"#),
            (
                "minecraft/recipe/repair_item",
                r#"{"type":"crafting_special_repairitem"}"#,
            ),
            ("test/worldgen/structure/a", r#"{"off":1}"#),
            (
                "test/dimension_type/a",
                r##"{"timelines":"#all","default_clock":"overworld"}"##,
            ),
            (
                "test/villager_trade/a",
                r#"{"gives":{"id":"stick"},"wants":{"id":"stick"}}"#,
            ),
            (
                "test/jukebox_song/a",
                r#"{"sound_event":{"sound_id":"test:none"}}"#,
            ),
            // Nothing lists a mod's triggers.
            (
                "test/advancement/a",
                r#"{"criteria":{"a":{"trigger":"sample:x"}}}"#,
            ),
            ("test/worldgen/noise/a", r#"{"base_octave":-3}"#),
            (
                "test/timeline/a",
                r#"{"clock":"overworld","time_markers":{"test:noon":{}}}"#,
            ),
            ("test/worldgen/block_state_provider/a", r#"{"id":"stone"}"#),
            (
                "test/worldgen/block_state_provider/a",
                r#"{"id":"stone","type":"test:none"}"#,
            ),
            (
                "test/worldgen/noise/a",
                r#"{"neoforge:conditions":[],"neoforge:value":{"base_octave":-3}}"#,
            ),
            // A type of a mod has fields of its own.
            (
                "test/dimension/a",
                r#"{"type":"overworld","generator":{"type":"sample:void","settings":"sample:x"}}"#,
            ),
            (
                "test/worldgen/template_pool/a",
                r#"{"fallback":"test:a","elements":[{"element":{"element_type":"sample:x","processors":"a"}}]}"#,
            ),
        ] {
            assert_eq!(refused(false, &[(file, text)]), [""; 0], "{file} {text}");
        }
    }

    #[test]
    fn what_a_mod_adds_to_a_definition_is_none_itself() {
        let add = r#"{"sunrise:add_to":"minecraft:villages","structures":[]}"#;
        let added = pack("sample", &[("sample/worldgen/structure_set/a", add)]);
        let data = DataPacks::new(&[&game(), &added]);
        let refused = refusals(&data, false, |_, _, _| true, &|_, _| Some(false));
        assert_eq!(refused, [""; 0]);
    }

    #[test]
    fn a_mods_own_file_refuses_no_world_and_excuses_no_pack() {
        let bad = [
            ("test/tags/timeline/a", r#"{"values":["test:none"]}"#),
            ("minecraft/tags/timeline/all", r#"{"values":["test:none"]}"#),
            ("test/worldgen/template_pool/a", r#"{"elements":[]}"#),
            ("test/trade_set/a", r#"{"trades":[]}"#),
        ];
        let sample = pack("sample", &bad);
        let check = |layers: &[&DataPack]| {
            let data = DataPacks::new(layers);
            refusals(&data, false, |_, _, _| true, &|_, _| Some(false))
        };
        assert_eq!(check(&[&game(), &sample]), [""; 0]);
        let world = pack("file/a", &bad[2..3]);
        assert_eq!(
            check(&[&game(), &sample, &world]),
            ["data/test/worldgen/template_pool/a.json: no key fallback"]
        );
    }

    /// The content build merges the mods' files into the game's own layer too.
    #[test]
    fn a_mods_file_merged_into_the_games_is_not_a_packs() {
        let bad = [
            (
                "minecraft/tags/timeline/all",
                r#"{"values":["minecraft:day","test:none"]}"#,
            ),
            ("test/recipe/a", r#"{"type":"crafting_special_repairitem"}"#),
        ];
        let sample = pack("sample", &bad);
        let changes = sample.list("data/").into_iter().map(|name| {
            let copy = crate::resource_source::Resource::file(sample.source.clone(), name.clone());
            (name, copy)
        });
        let merged = ResourceSource::overlay_with_layers(
            game().source.clone(),
            changes.collect(),
            BTreeSet::new(),
            BTreeMap::new(),
            None,
        );
        // A dedicated server's prepared resources lie under a view of their own.
        for merged in [merged.clone().restricted_to_server(), merged] {
            let merged = DataPack::from_source("vanilla".into(), merged);
            let check = |world: &[(&str, &str)]| {
                let data = DataPacks::new(&[&merged, &sample, &pack("file/a", world)]);
                refusals(&data, false, |_, _, _| true, &|_, _| Some(false))
            };
            let harmless = (
                "minecraft/tags/timeline/all",
                r#"{"values":["minecraft:day"]}"#,
            );
            assert_eq!(check(&[harmless]), [""; 0]);
            let repair = ("test/recipe/b", bad[1].1);
            assert_eq!(
                check(&[harmless, repair]),
                ["data/test/recipe/b.json: another recipe is a crafting_special_repairitem"]
            );
        }
    }

    #[test]
    fn a_field_of_another_type_and_a_mods_type_are_not_held_to_the_games() {
        for (file, text) in [
            (
                "test/worldgen/structure/a",
                r#"{"type":"igloo","biomes":[],"spawn_overrides":{},"step":"raw_generation","start_pool":"test:none"}"#,
            ),
            (
                "test/worldgen/structure/a",
                r#"{"type":"test:tower","biomes":[]}"#,
            ),
            (
                "test/dimension/a",
                r#"{"type":"overworld","generator":{"type":"flat","settings":{},"biome_source":{"type":"test:none"}}}"#,
            ),
        ] {
            let data = DataPacks::new(&[&game(), &pack("file/a", &[(file, text)])]);
            let known = |kind: &str, id: &str| {
                Some(
                    kind.ends_with("structure_type")
                        || kind.ends_with("generator") && id != "test:none",
                )
            };
            assert_eq!(
                refusals(&data, false, |_, _, _| true, &known),
                [""; 0],
                "{text}"
            );
        }
    }

    #[test]
    fn a_reload_reads_the_reloadable_registries_alone() {
        let bad = r#"{"values":["test:none"]}"#;
        assert!(refused(true, &[("test/tags/timeline/a", bad)]).is_empty());
        assert_eq!(refused(true, &[("test/tags/recipe/a", bad)]).len(), 1);
    }

    #[test]
    fn what_a_filter_takes_away_leaves_the_games_own_files_unbound() {
        let left = |path: &str| {
            let meta = serde_json::json!({"filter": {"block": [{"path": path}]}});
            let filter = pack("file/a", &[]).with_filter(filter_of("test", &meta));
            refusals(
                &DataPacks::new(&[&game(), &filter]),
                false,
                |_, _, _| true,
                &|_, _| Some(false),
            )
        };
        assert_eq!(
            left("^painting_variant/.*"),
            ["registry minecraft:painting_variant must not be empty"]
        );
        assert_eq!(
            left("^(tags/)?timeline/.*"),
            [
                "data/minecraft/dimension_type/overworld.json: unbound value #minecraft:all in \
              registry minecraft:timeline"
            ]
        );
        assert_eq!(left("^world_clock/.*").len(), 1);
        assert!(left("^recipe/.*").is_empty());
    }
}
