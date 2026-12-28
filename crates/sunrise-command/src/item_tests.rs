//! The `~` tests of an item predicate argument: what their codecs refuse, in vanilla's words.
use super::args::{Registries, parse_identifier};
use super::codec::{get, no_key, not_list, not_map, snbt};
use super::component::identifier;
use super::item::decode_component;
use std::borrow::Cow;
use sunrise_core::java_number::double_to_string;
use sunrise_core::nbt::{Compound, Tag, numeric_int};
use sunrise_world::datafix::dynamic::as_number;

/// A codec error; `partial` when the codec still decoded something, so an either keeps this error alone.
struct Refusal {
    message: String,
    partial: bool,
}
type Check = Result<(), Refusal>;
type Test<'a> = &'a dyn Fn(&Tag) -> Check;

fn refuse(message: impl Into<String>) -> Check {
    Err(Refusal {
        message: message.into(),
        partial: false,
    })
}

fn partial(message: impl Into<String>) -> Check {
    Err(Refusal {
        message: message.into(),
        partial: true,
    })
}

fn either(first: Check, second: impl FnOnce() -> Check) -> Check {
    let Err(first) = first else { return Ok(()) };
    let Err(second) = second() else {
        return Ok(());
    };
    if first.partial {
        return Err(first);
    }
    if second.partial {
        return Err(second);
    }
    refuse(super::codec::either(first.message, second.message))
}

/// The errors of a record or a list, the last one first.
fn all(errors: Vec<String>) -> Check {
    if errors.is_empty() {
        return Ok(());
    }
    partial(errors.into_iter().rev().collect::<Vec<_>>().join("; "))
}

fn record(t: &Tag, required: bool, fields: &[(&str, Test)]) -> Check {
    let Tag::Compound(map) = t else {
        return refuse(not_map(t));
    };
    let mut errors = Vec::new();
    for (name, test) in fields {
        match get(map, name) {
            Some(value) => errors.extend(test(value).err().map(|error| error.message)),
            None if required => errors.push(no_key(name, t)),
            None => {}
        }
    }
    all(errors)
}

/// The elements of a list or a number array.
fn elements(t: &Tag) -> Option<Cow<'_, [Tag]>> {
    Some(match t {
        Tag::List(values) => Cow::Borrowed(values),
        Tag::ByteArray(values) => values.iter().map(|v| Tag::Byte(v.cast_signed())).collect(),
        Tag::IntArray(values) => values.iter().map(|v| Tag::Int(*v)).collect(),
        Tag::LongArray(values) => values.iter().map(|v| Tag::Long(*v)).collect(),
        _ => return None,
    })
}

fn list(t: &Tag, test: Test) -> Check {
    let Some(values) = elements(t) else {
        return refuse(not_list(t));
    };
    let errors = values.iter().filter_map(|value| test(value).err());
    all(errors.map(|error| error.message).collect())
}

pub(super) fn is_list(t: &Tag) -> bool {
    elements(t).is_some()
}

/// A map read by key: each entry's errors, the last entry first, then the entries that were left out.
fn entries(t: &Tag, test: &dyn Fn(&str, &Tag) -> Vec<String>) -> Check {
    let Tag::Compound(map) = t else {
        return refuse(not_map(t));
    };
    let mut errors = Vec::new();
    let mut missed = Compound::new();
    for (key, value) in map {
        let found = test(&key.to_string_lossy(), value);
        if !found.is_empty() {
            errors.splice(0..0, found);
            missed.insert(key.clone(), value.clone());
        }
    }
    if errors.is_empty() {
        return Ok(());
    }
    let missed = snbt(&Tag::Compound(missed));
    partial(format!("{} missed input: {missed}", errors.join("; ")))
}

fn number(t: &Tag) -> Check {
    match as_number(t) {
        Some(_) => Ok(()),
        None => refuse("Not a number"),
    }
}

fn string(t: &Tag) -> Check {
    match t {
        Tag::String(_) => Ok(()),
        _ => refuse("Not a string"),
    }
}

/// `{min, max}` or one number; `shown` is a bound as an error prints it.
fn bounds<T: PartialOrd>(t: &Tag, read: fn(&Tag) -> Option<T>, shown: fn(T) -> String) -> Check {
    either(
        record(t, false, &[("min", &number), ("max", &number)]),
        || number(t),
    )?;
    let bound = |name| t.get(name).and_then(read);
    match (bound("min"), bound("max")) {
        (Some(min), Some(max)) if min > max => refuse(format!(
            "Swapped bounds in range: Optional[{}] is higher than Optional[{}]",
            shown(min),
            shown(max)
        )),
        _ => Ok(()),
    }
}

fn ints(t: &Tag) -> Check {
    bounds(t, numeric_int, |bound| bound.to_string())
}

fn doubles(t: &Tag) -> Check {
    let read = |t: &Tag| as_number(t).map(|bound| bound.double_value());
    bounds(t, read, double_to_string)
}

fn one_of(t: &Tag, known: &[&str]) -> Check {
    string(t)?;
    match t {
        Tag::String(name) if !known.contains(&&*name.to_string_lossy()) => {
            refuse(format!("Unknown element name:{}", name.to_string_lossy()))
        }
        _ => Ok(()),
    }
}

/// `#tag`, one id or a list of ids, all of which the registry must have.
fn names(t: &Tag, reg: &Registries, registry: &str) -> Check {
    let entry = |t: &Tag| -> Check {
        let id = named(t)?;
        if reg.ids(registry).contains(&id) {
            return Ok(());
        }
        refuse(format!(
            "Failed to get element {id} from registry {registry}"
        ))
    };
    let tag = match t {
        Tag::String(text) => match text.to_string_lossy().strip_prefix('#') {
            Some(tag) => named(&Tag::String(tag.into())).map(Some),
            None => refuse("Not a tag id").map(|()| None),
        },
        _ => refuse("Not a string").map(|()| None),
    };
    match tag {
        Ok(Some(tag)) if !has_tag(reg, registry, &tag) => {
            refuse(format!("Missing tag: '{tag}' in '{registry}'"))
        }
        tag => either(tag.map(|_| ()), || either(list(t, &entry), || entry(t))),
    }
}

/// An id with its namespace.
fn named(t: &Tag) -> Result<String, Refusal> {
    let refused = |message| Refusal {
        message,
        partial: false,
    };
    identifier(t).map_err(refused)?;
    let Tag::String(text) = t else {
        return Err(refused("Not a string".to_owned()));
    };
    let text = text.to_string_lossy();
    parse_identifier(&text).ok_or_else(|| refused(format!("Not a valid resource location: {text}")))
}

fn has_tag(reg: &Registries, registry: &str, tag: &String) -> bool {
    match &reg.enchantment_tags {
        Some(live) if registry == "minecraft:enchantment" => live.contains(tag),
        _ => reg.tags(registry).contains(tag),
    }
}

/// Tests of a list's elements: some hold one, a number hold one, or how many there are.
fn collection(t: &Tag, test: Test) -> Check {
    let counted = |t: &Tag| record(t, true, &[("test", test), ("count", &ints)]);
    let contains = |t: &Tag| list(t, test);
    let count = |t: &Tag| list(t, &counted);
    record(
        t,
        false,
        &[("contains", &contains), ("count", &count), ("size", &ints)],
    )
}

fn explosion(t: &Tag) -> Check {
    let shape = |t: &Tag| one_of(t, &["small_ball", "large_ball", "star", "creeper", "burst"]);
    let fields: &[(&str, Test)] = &[
        ("shape", &shape),
        ("has_twinkle", &number),
        ("has_trail", &number),
    ];
    record(t, false, fields)
}

/// A key of a registry, with its error.
fn key(name: &str, reg: &Registries, registry: &str) -> Result<String, String> {
    let id = named(&Tag::String(name.into())).map_err(|error| error.message)?;
    if reg.ids(registry).contains(&id) {
        return Ok(id);
    }
    Err(format!(
        "Unknown registry key in ResourceKey[minecraft:root / {registry}]: {id}"
    ))
}

const COMPONENTS: &str = "minecraft:data_component_type";
const TESTS: &str = "minecraft:data_component_predicate_type";

fn item(t: &Tag, reg: &Registries) -> Check {
    let items = |t: &Tag| names(t, reg, "minecraft:item");
    // A key that can't be read is refused twice: as the key, and for the value it would read.
    let persistent = |name: &str| {
        let id = key(name, reg, COMPONENTS)?;
        if sunrise_world::item_defaults::is_transient_component(&id) {
            return Err(format!("Encountered transient component {id}"));
        }
        Ok(id)
    };
    let components = |t: &Tag| {
        entries(t, &|name, value| match persistent(name) {
            Ok(id) => decode_component(&id, value, reg)
                .err()
                .into_iter()
                .collect(),
            Err(error) => vec![error.clone(), error],
        })
    };
    let predicates = |t: &Tag| {
        entries(t, &|name, value| {
            let id = key(name, reg, TESTS).or_else(|first| {
                key(name, reg, COMPONENTS).map_err(|second| super::codec::either(first, second))
            });
            match id {
                Ok(id) => component(&id, value, reg)
                    .err()
                    .map(|error| error.message)
                    .into_iter()
                    .collect(),
                Err(error) => vec![error.clone(), error],
            }
        })
    };
    let fields: &[(&str, Test)] = &[
        ("items", &items),
        ("count", &ints),
        ("components", &components),
        ("predicates", &predicates),
    ];
    sunrise_core::nbt::with_tree_stack(|| record(t, false, fields))
}

fn custom_data(t: &Tag) -> Check {
    if matches!(t, Tag::Compound(_)) {
        return Ok(());
    }
    let text = match t {
        Tag::String(text) => match super::snbt::parse_fully(&text.to_string_lossy()) {
            Ok(Tag::Compound(_)) => return Ok(()),
            Ok(other) => format!("Expected compound tag, got {}", snbt(&other)),
            Err(error) => error.with_context().plain(),
        },
        _ => "Not a string".to_owned(),
    };
    let own = format!("Not a compound tag: {}", snbt(t));
    refuse(super::codec::either(text, own))
}

/// The test of `id`, or of a component that is only asked for.
fn component(id: &str, t: &Tag, reg: &Registries) -> Check {
    let field = |name, test: Test| record(t, false, &[(name, test)]);
    match id {
        "minecraft:damage" => record(t, false, &[("durability", &ints), ("damage", &ints)]),
        "minecraft:enchantments" | "minecraft:stored_enchantments" => list(t, &|t| {
            let enchantments = |t: &Tag| names(t, reg, "minecraft:enchantment");
            record(
                t,
                false,
                &[("enchantments", &enchantments), ("levels", &ints)],
            )
        }),
        "minecraft:potion_contents" => {
            let effect = |t: &Tag| {
                let fields: &[(&str, Test)] = &[
                    ("amplifier", &ints),
                    ("duration", &ints),
                    ("ambient", &number),
                    ("visible", &number),
                ];
                record(t, false, fields)
            };
            let effects = |t: &Tag| {
                entries(t, &|name, value| {
                    let value = effect(value).err().map(|error| error.message);
                    let name = key(name, reg, "minecraft:mob_effect").err();
                    value.into_iter().chain(name).collect()
                })
            };
            let potions = |t: &Tag| names(t, reg, "minecraft:potion");
            let effects = |t: &Tag| collection(t, &effects);
            record(t, false, &[("potions", &potions), ("effects", &effects)])
        }
        "minecraft:custom_data" => custom_data(t),
        "minecraft:container" | "minecraft:bundle_contents" => {
            field("items", &|t| collection(t, &|t| item(t, reg)))
        }
        "minecraft:firework_explosion" => explosion(t),
        "minecraft:fireworks" => {
            let explosions = |t: &Tag| collection(t, &explosion);
            record(
                t,
                false,
                &[("explosions", &explosions), ("flight_duration", &ints)],
            )
        }
        "minecraft:writable_book_content" => field("pages", &|t| collection(t, &string)),
        "minecraft:written_book_content" => {
            let page = |t: &Tag| match super::component::decode(t) {
                Ok(()) => Ok(()),
                Err(message) => refuse(message),
            };
            let pages = |t: &Tag| collection(t, &page);
            let fields: &[(&str, Test)] = &[
                ("pages", &pages),
                ("author", &string),
                ("title", &string),
                ("generation", &ints),
                ("resolved", &number),
            ];
            record(t, false, fields)
        }
        "minecraft:attribute_modifiers" => {
            let attribute = |t: &Tag| names(t, reg, "minecraft:attribute");
            let id = |t: &Tag| named(t).map(|_| ());
            let operation = |t: &Tag| {
                let known = ["add_value", "add_multiplied_base", "add_multiplied_total"];
                one_of(t, &known)
            };
            let slot = |t: &Tag| {
                let known = [
                    "any", "mainhand", "offhand", "hand", "feet", "legs", "chest", "head", "armor",
                    "body", "saddle",
                ];
                one_of(t, &known)
            };
            let fields: &[(&str, Test)] = &[
                ("attribute", &attribute),
                ("id", &id),
                ("amount", &doubles),
                ("operation", &operation),
                ("slot", &slot),
            ];
            field("modifiers", &|t| {
                collection(t, &|t| record(t, false, fields))
            })
        }
        "minecraft:trim" => {
            let material = |t: &Tag| names(t, reg, "minecraft:trim_material");
            let pattern = |t: &Tag| names(t, reg, "minecraft:trim_pattern");
            record(t, false, &[("material", &material), ("pattern", &pattern)])
        }
        "minecraft:jukebox_playable" => field("song", &|t| names(t, reg, "minecraft:jukebox_song")),
        "minecraft:villager/variant" => names(t, reg, "minecraft:villager_type"),
        // A test a mod registered has a codec of its own.
        _ if reg.ids(TESTS).iter().any(|test| test == id) => Ok(()),
        _ => record(t, false, &[]),
    }
}

/// Whether the test `id` reads `t`, `id` being a test's type, a component or `minecraft:count`.
pub fn decode(id: &str, t: &Tag, reg: &Registries) -> Result<(), String> {
    let read = match id {
        "minecraft:count" => ints(t),
        _ => component(id, t, reg),
    };
    read.map_err(|error| error.message)
}

/// The least and the greatest count a `count` term admits, as [`decode`] took it.
pub fn count_bounds(t: &Tag) -> (Option<i32>, Option<i32>) {
    match t {
        Tag::Compound(_) => {
            let bound = |name| t.get(name).and_then(numeric_int);
            (bound("min"), bound("max"))
        }
        exact => (numeric_int(exact), numeric_int(exact)),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn refusal(id: &str, text: &str) -> String {
        let mut reg = Registries::default();
        reg.items = vec!["minecraft:stick".to_owned()];
        reg.effects = vec!["minecraft:speed".to_owned()];
        let tag = sunrise_core::nbt::parse_snbt(text).unwrap().0;
        decode(id, &tag, &reg).err().unwrap_or_default()
    }

    /// The texts are those of the vanilla 26.3 server.
    #[test]
    fn a_value_no_codec_reads_is_refused_in_vanillas_words() {
        let number = |text: &str| {
            format!("Failed to parse either. First: Not a map: {text}; Second: Not a number")
        };
        for (id, text, expected) in [
            ("damage", "{}", String::new()),
            ("damage", "3", "Not a map: 3".into()),
            ("damage", "{damage:{min:\"a\"}}", "Not a number".into()),
            (
                "damage",
                "{damage:\"a\",durability:\"b\"}",
                format!("{}; {}", number("\"a\""), number("\"b\"")),
            ),
            (
                "potion_contents",
                "{effects:{contains:[{nope:{},nah:{}}]}}",
                "Unknown registry key in ResourceKey[minecraft:root / minecraft:mob_effect]: \
                 minecraft:nope; Unknown registry key in ResourceKey[minecraft:root / \
                 minecraft:mob_effect]: minecraft:nah missed input: {nah:{},nope:{}}"
                    .into(),
            ),
            (
                "count",
                "{min:3,max:1}",
                "Swapped bounds in range: Optional[3] is higher than Optional[1]".into(),
            ),
            ("enchantments", "[I;1]", "Not a map: 1".into()),
            ("enchantments", "[I;]", String::new()),
            (
                "container",
                "{items:{contains:[{items:[\"stick\",\"nope\"]}]}}",
                "Failed to get element minecraft:nope from registry minecraft:item".into(),
            ),
            (
                "container",
                "{items:{contains:[{items:\"#nope\"}]}}",
                "Missing tag: 'minecraft:nope' in 'minecraft:item'".into(),
            ),
            (
                "container",
                "{items:{count:[{}]}}",
                "No key count in MapLike[{}]; No key test in MapLike[{}]".into(),
            ),
            (
                "potion_contents",
                "{effects:{contains:[{speed:3}]}}",
                "Not a map: 3 missed input: {speed:3}".into(),
            ),
            (
                "attribute_modifiers",
                "{modifiers:{contains:[{amount:{min:3,max:1}}]}}",
                "Swapped bounds in range: Optional[3.0] is higher than Optional[1.0]".into(),
            ),
            ("max_stack_size", "3", "Not a map: 3".into()),
        ] {
            assert_eq!(
                refusal(&format!("minecraft:{id}"), text),
                expected,
                "{id}~{text}"
            );
        }
    }
}
