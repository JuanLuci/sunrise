//! What a vanilla entity reads of the NBT it is given: the fields its type has, and of their items
//! the readable part. A field whose items can be read whole is left as it is written.
use super::args::Registries;
use super::block_fields::{codec, stack, stacks};
use super::codec::get;
use super::entity_field_names::Read;
use super::item_tests::{COMPONENTS, Check, component_as_read, entries, entry, named};
use sunrise_core::nbt::{Compound, JavaString, Tag, numeric_int};

/// The registries an item is read with, and whether an item id is one of them.
pub struct Known<'a> {
    pub registries: &'a Registries,
    pub item: &'a dyn Fn(&str) -> bool,
    /// Whether a field's value, or a stack in it, was the entity's before this read: all of them
    /// in the world's files, and in a write those it left alone. Such a one that names something
    /// of a mod in `away` stays as it is, for when the mod is back.
    pub had: &'a dyn Fn(&str, &Tag) -> bool,
    /// The namespaces, and single names, of the mods the world was saved with that aren't loaded.
    pub away: &'a [String],
    /// Whether a namespaced name is of a mod that is loaded.
    pub owned: &'a dyn Fn(&str) -> bool,
}

/// Whether `t` names, at any depth, something of a mod that is away.
pub fn absent(t: &Tag, known: &Known<'_>) -> bool {
    let gone = |name: &str| {
        let id = name.strip_prefix('!').unwrap_or(name);
        id.split_once(':').is_some_and(|(space, _)| {
            known.away.iter().any(|away| away == space || away == id)
                && !(known.item)(id)
                // ORDER-FREE: any() is order-free
                && !known.registries.by_registry.values().any(|registry| {
                    registry.ids.binary_search_by(|known| known.as_str().cmp(id)).is_ok()
                })
        })
    };
    match t {
        Tag::String(name) => gone(&name.to_string_lossy()),
        Tag::List(list) => list.iter().any(|t| absent(t, known)),
        Tag::Compound(map) => map
            .iter()
            // It holds anything at all, so what it says names nothing.
            .filter(|(name, _)| name.to_string_lossy() != "minecraft:custom_data")
            .any(|(name, value)| gone(&name.to_string_lossy()) || absent(value, known)),
        _ => false,
    }
}

fn kept(name: &str, t: &Tag, known: &Known<'_>) -> bool {
    !known.away.is_empty() && absent(t, known) && (known.had)(name, t)
}

/// Drops the fields of `tag` that a vanilla type `kind` doesn't read, as its next save would. What a
/// mod may have put there stays: a field named after a mod that is loaded or away, and, while one is
/// away, any other the entity already had, as nothing tells whose it is.
pub fn drop_unread(kind: &str, tag: &mut Tag, known: &Known<'_>) {
    let (Some(read), Tag::Compound(map)) = (Read::of(kind), tag) else {
        return;
    };
    let stays = |name: &JavaString, value: &Tag| {
        read.has(name) || {
            let name = name.to_string_lossy();
            let ours = extra(kind, &name);
            ours || of_a_mod(&name, known) || !known.away.is_empty() && (known.had)(&name, value)
        }
    };
    if !map.iter().all(|(name, value)| stays(name, value)) {
        map.retain(|name, value| stays(name, value));
    }
}

/// A field that Sunrise keeps in an entity's save and vanilla doesn't know: the lifetime a mod gave
/// a dropped item. The others are named `sunrise:…`.
fn extra(kind: &str, name: &str) -> bool {
    kind == "minecraft:item" && name == "Lifespan"
}

fn of_a_mod(name: &str, known: &Known<'_>) -> bool {
    name.split_once(':').is_some_and(|(space, _)| match space {
        "minecraft" => false,
        // The second is where a NeoForge world has its mods' data.
        "sunrise" | "neoforge" => true,
        _ => known.away.iter().any(|away| away == space || away == name) || (known.owned)(name),
    })
}

/// The fields with one stack of an entity type.
fn single(kind: &str) -> &'static [&'static str] {
    match kind.strip_prefix("minecraft:").unwrap_or(kind) {
        "item" | "item_frame" | "glow_item_frame" | "eye_of_ender" | "fireball"
        | "small_fireball" | "snowball" | "egg" | "ender_pearl" | "experience_bottle"
        | "splash_potion" | "lingering_potion" => &["Item"],
        "item_display" | "ominous_item_spawner" => &["item"],
        "arrow" | "spectral_arrow" | "trident" => &["item", "weapon"],
        "firework_rocket" => &["FireworksItem"],
        _ => &[],
    }
}

/// Whether the type has slots, and whether a loot table stands in for them.
fn slots(kind: &str) -> Option<bool> {
    let name = kind.strip_prefix("minecraft:").unwrap_or(kind);
    match name {
        "chest_minecart" | "hopper_minecart" => Some(true),
        "donkey" | "mule" | "llama" | "trader_llama" => Some(false),
        _ if name.ends_with("_chest_boat") || name.ends_with("_chest_raft") => Some(true),
        _ => None,
    }
}

/// Leaves of the items of `tag` what an entity of its type reads, and gives the errors for the rest.
/// Passengers are not read here.
pub fn settle(kind: &str, living: bool, tag: &mut Tag, known: &Known<'_>) -> Vec<String> {
    let Tag::Compound(map) = tag else {
        return Vec::new();
    };
    let reg = known.registries;
    let mut errors = Vec::new();
    for name in single(kind) {
        if let Some(given) = map.get_str(name)
            && !whole(given, false, known)
            && !kept(name, given, known)
        {
            let read = codec(name, given, stack(given, reg, false), &mut errors);
            put(map, name, read);
        }
    }
    if living
        && let Some(given) = map.get_str("equipment")
        && !matches!(given, Tag::Compound(slots) if slots.iter().all(|(slot, given)| {
            SLOTS.contains(&slot.to_string_lossy().as_str()) && whole(given, false, known)
        }))
    {
        let mut given = given.clone();
        let mut stay = Vec::new();
        if let Tag::Compound(worn) = &mut given {
            for slot in SLOTS {
                if worn
                    .get_str(slot)
                    .is_some_and(|t| kept("equipment", t, known))
                {
                    stay.extend(worn.remove_str(slot).map(|stack| (slot, stack)));
                }
            }
        }
        let mut read = codec("equipment", &given, equipment(&given, reg), &mut errors);
        if !stay.is_empty() {
            let worn = read.get_or_insert_with(|| Tag::Compound(Compound::new()));
            if let Tag::Compound(worn) = worn {
                for (slot, stack) in stay {
                    worn.insert(slot.into(), stack);
                }
            }
        }
        put(map, "equipment", read);
    }
    let rolls =
        |map: &Compound| matches!(map.get_str("LootTable"), Some(table) if named(table).is_ok());
    if let Some(loot) = slots(kind)
        && !(loot && rolls(map))
    {
        settle_list(map, "Items", true, known, &mut errors);
    }
    if matches!(
        kind,
        "minecraft:villager"
            | "minecraft:wandering_trader"
            | "minecraft:piglin"
            | "minecraft:pillager"
            | "minecraft:allay"
    ) {
        settle_list(map, "Inventory", false, known, &mut errors);
    }
    errors
}

fn settle_list(
    map: &mut Compound,
    name: &str,
    slot: bool,
    known: &Known<'_>,
    errors: &mut Vec<String>,
) {
    if let Some(given) = map.get_str(name)
        && !matches!(given, Tag::List(list) if list.iter().all(|given| whole(given, slot, known)))
    {
        let stays = |t: &Tag| kept(name, t, known);
        let read = match given {
            Tag::List(list) if list.iter().any(stays) => {
                let mut read = Vec::with_capacity(list.len());
                for given in list {
                    if stays(given) {
                        read.push(given.clone());
                        continue;
                    }
                    let one = Tag::List(vec![given.clone()]);
                    if let Some(Tag::List(one)) = stacks(name, &one, known.registries, slot, errors)
                    {
                        read.extend(one);
                    }
                }
                Some(Tag::List(read))
            }
            _ => stacks(name, given, known.registries, slot, errors),
        };
        put(map, name, read);
    }
}

fn put(map: &mut Compound, name: &str, read: Option<Tag>) {
    match read {
        Some(read) => {
            map.insert(name.into(), read);
        }
        None => {
            map.remove_str(name);
        }
    }
}

const SLOTS: [&str; 8] = [
    "mainhand", "offhand", "feet", "legs", "chest", "head", "body", "saddle",
];

fn equipment(t: &Tag, reg: &Registries) -> Check {
    entries(t, &|slot, given| {
        if SLOTS.contains(&slot) {
            entry(slot.to_owned(), stack(given, reg, false))
        } else {
            let error = format!("Unknown element name:{slot}");
            (vec![error], None)
        }
    })
}

/// Whether a stack is read as it is written, without building what is read.
fn whole(t: &Tag, slot: bool, known: &Known<'_>) -> bool {
    let Tag::Compound(map) = t else {
        return false;
    };
    let Some(Tag::String(id)) = get(map, "id") else {
        return false;
    };
    let id = id.to_string_lossy();
    if id == "minecraft:air" || !id.contains(':') || !(known.item)(&id) {
        return false;
    }
    let in_range = |n: i32| sunrise_world::item_defaults::stack_count_in_range(&id, n.into());
    if !get(map, "count").is_none_or(|n| numeric_int(n).is_some_and(in_range)) {
        return false;
    }
    if slot && !get(map, "Slot").is_none_or(|n| numeric_int(n).is_some()) {
        return false;
    }
    match get(map, "components") {
        None => true,
        Some(Tag::Compound(components)) => components.iter().all(|(name, value)| {
            let name = name.to_string_lossy();
            let (id, given) = match name.strip_prefix('!') {
                Some(id) => (id, false),
                None => (name.as_str(), true),
            };
            id.contains(':')
                && has(known, COMPONENTS, id)
                && !sunrise_world::item_defaults::is_transient_component(id)
                && (!given
                    || plain(id, value, known)
                    || component_as_read(id, value, known.registries).is_ok())
        }),
        Some(_) => false,
    }
}

fn has(known: &Known<'_>, registry: &str, id: &str) -> bool {
    let ids = known.registries.ids(registry);
    ids.binary_search_by(|known| known.as_str().cmp(id)).is_ok()
}

/// Whether the usual form of a common component is read as it is written. Its codec would say so
/// too, and a chunk full of chests asks for each stack; anything else is left to the codec.
fn plain(id: &str, value: &Tag, known: &Known<'_>) -> bool {
    match (id, value) {
        ("minecraft:damage" | "minecraft:repair_cost", Tag::Int(n)) => *n >= 0,
        ("minecraft:custom_name" | "minecraft:item_name", Tag::String(_)) => true,
        ("minecraft:lore", Tag::List(lines)) => {
            lines.len() <= 256 && lines.iter().all(|line| matches!(line, Tag::String(_)))
        }
        ("minecraft:enchantments" | "minecraft:stored_enchantments", Tag::Compound(levels)) => {
            levels.iter().all(|(id, level)| {
                matches!(level, Tag::Int(1..=255))
                    && has(known, "minecraft:enchantment", &id.to_string_lossy())
            })
        }
        ("minecraft:container", Tag::List(slots)) => {
            slots.len() <= 256
                && slots.iter().all(|slot| {
                    matches!(slot, Tag::Compound(slot)
                        if matches!(get(slot, "slot"), Some(Tag::Int(0..=255)))
                            && get(slot, "item").is_some_and(|item| whole(item, false, known)))
                })
        }
        _ => false,
    }
}

#[cfg(test)]
#[path = "entity_fields_tests.rs"]
mod tests;
