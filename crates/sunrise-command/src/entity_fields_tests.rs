use super::*;
use sunrise_core::nbt::parse_snbt;

fn settled(kind: &str, living: bool, given: &str) -> (Tag, Vec<String>) {
    settled_from(false, kind, living, given)
}

fn settled_from(had: bool, kind: &str, living: bool, given: &str) -> (Tag, Vec<String>) {
    let registries = Registries {
        items: vec![
            "minecraft:stick".into(),
            "minecraft:dirt".into(),
            "minecraft:air".into(),
            "sample:gem".into(),
        ],
        ..Default::default()
    };
    let export = r#"{"by_registry": {"minecraft:data_component_type": {"ids": ["minecraft:lore", "minecraft:damage"], "tags": []}}}"#;
    let mut registries = registries;
    registries.by_registry = Registries::from_export(&export.parse().unwrap()).by_registry;
    let items = registries.items.clone();
    let known = Known {
        registries: &registries,
        item: &|id| items.iter().any(|item| item == id),
        had: &|_, _| had,
        away: &["gone".into(), "shared:one".into()],
    };
    let mut tag = parse_snbt(given).unwrap().0;
    let errors = settle(&format!("minecraft:{kind}"), living, &mut tag, &known);
    (tag, errors)
}

#[test]
fn an_entity_keeps_the_readable_part_of_its_items() {
    for (kind, living, given, read, errors) in [
        (
            "item",
            false,
            r#"{Item:{id:"stick",components:{lore:["a",3,"b"]}}}"#,
            r#"{Item:{id:"minecraft:stick",components:{lore:["a","b"]}}}"#,
            1,
        ),
        (
            "item_frame",
            false,
            r#"{Item:{id:"nope"},Fixed:1b}"#,
            "{Fixed:1b}",
            1,
        ),
        (
            "arrow",
            false,
            r#"{item:3,weapon:{id:"stick",count:0}}"#,
            r#"{weapon:{id:"minecraft:stick",count:1}}"#,
            2,
        ),
        (
            "zombie",
            true,
            r#"{equipment:{mainhand:{id:"stick",count:0},head:{id:"nope"},tail:{id:"stick"}}}"#,
            r#"{equipment:{mainhand:{id:"minecraft:stick",count:1}}}"#,
            1,
        ),
        (
            "chest_minecart",
            false,
            r#"{Items:[{Slot:0b,id:"nope"},{Slot:1b,id:"dirt"}]}"#,
            r#"{Items:[{Slot:1b,id:"minecraft:dirt"}]}"#,
            1,
        ),
        (
            "allay",
            true,
            r#"{Inventory:[{id:"nope"},{id:"dirt"}]}"#,
            r#"{Inventory:[{id:"minecraft:dirt"}]}"#,
            1,
        ),
        // A table stands in for the slots, and a type without the field doesn't read it.
        (
            "oak_chest_boat",
            false,
            r#"{LootTable:"a:b",Items:3}"#,
            r#"{LootTable:"a:b",Items:3}"#,
            0,
        ),
        (
            "marker",
            false,
            "{Item:3,equipment:3}",
            "{Item:3,equipment:3}",
            0,
        ),
    ] {
        let (tag, found) = settled(kind, living, given);
        assert_eq!(tag, parse_snbt(read).unwrap().0, "{given}");
        assert_eq!(found.len(), errors, "{given}: {found:?}");
    }
}

#[test]
fn custom_data_and_frost_are_left_as_they_are_saved() {
    for (given, read) in [
        ("{data:{},TicksFrozen:0,Air:0}", "{Air:0}"),
        ("{TicksFrozen:-3}", "{}"),
        ("{data:{k:1},TicksFrozen:9}", "{data:{k:1},TicksFrozen:9}"),
        ("{TicksFrozen:9b}", "{TicksFrozen:9}"),
        ("{TicksFrozen:9.7f}", "{TicksFrozen:9}"),
        ("{TicksFrozen:4294967305L}", "{TicksFrozen:9}"),
        (r#"{TicksFrozen:"9",data:5}"#, "{}"),
        ("{data:[1]}", "{}"),
        (r#"{data:"{k:1}"}"#, "{data:{k:1}}"),
        (r#"{data:"{k:1} x"}"#, "{}"),
        (r#"{data:"{}"}"#, "{}"),
    ] {
        let read = parse_snbt(read).unwrap().0;
        assert_eq!(settled("marker", false, given), (read, vec![]), "{given}");
    }
}

/// The short way says yes only where the codec does, and leaves the value as it is.
#[test]
fn a_plain_component_is_one_its_codec_reads_as_written() {
    let registries = Registries {
        items: vec!["minecraft:stick".into()],
        enchantments: vec!["minecraft:mending".into()],
        ..Default::default()
    };
    let known = Known {
        registries: &registries,
        item: &|id| id == "minecraft:stick",
        had: &|_, _| false,
        away: &[],
    };
    for (id, value, short) in [
        ("damage", "3", true),
        ("damage", "-1", false),
        ("damage", "3b", false),
        ("repair_cost", "0", true),
        ("custom_name", r#""a""#, true),
        ("custom_name", r#"{text:"a"}"#, false),
        ("lore", r#"["a","b"]"#, true),
        ("lore", r#"["a",3]"#, false),
        ("enchantments", r#"{"minecraft:mending":255}"#, true),
        ("enchantments", r#"{"minecraft:mending":0}"#, false),
        ("enchantments", r#"{"minecraft:none":1}"#, false),
        ("enchantments", "{mending:1}", false),
        (
            "container",
            r#"[{slot:0,item:{id:"minecraft:stick",count:2}}]"#,
            true,
        ),
        (
            "container",
            r#"[{slot:256,item:{id:"minecraft:stick"}}]"#,
            false,
        ),
        (
            "container",
            r#"[{slot:0,item:{id:"minecraft:none"}}]"#,
            false,
        ),
        ("rarity", r#""common""#, false),
    ] {
        let id = format!("minecraft:{id}");
        let value = parse_snbt(value).unwrap().0;
        assert_eq!(plain(&id, &value, &known), short, "{id} {value:?}");
        if short {
            assert!(
                component_as_read(&id, &value, &registries).is_ok(),
                "{id} {value:?}"
            );
        }
    }
}

/// What a mod that is away left in the world's files waits there for it; a command's is read.
#[test]
fn a_saved_item_of_a_mod_that_is_not_installed_stays() {
    for (kind, given) in [
        ("item", r#"{Item:{id:"gone:sword",count:1}}"#),
        (
            "item",
            r#"{Item:{id:"minecraft:stick",components:{"gone:energy":5}}}"#,
        ),
        (
            "item",
            r#"{Item:{id:"minecraft:stick",components:{"minecraft:lore":["a"],"gone:x":{},"minecraft:damage":1}}}"#,
        ),
        (
            "item",
            r#"{Item:{id:"minecraft:stick",components:{"minecraft:enchantments":{"gone:smite":3}}}}"#,
        ),
        (
            "item",
            r#"{Item:{id:"minecraft:stick",components:{"minecraft:trim":{material:"gone:ruby",pattern:"minecraft:coast"}}}}"#,
        ),
        ("zombie", r#"{equipment:{mainhand:{id:"gone:sword"}}}"#),
        (
            "chest_minecart",
            r#"{Items:[{Slot:0b,id:"minecraft:dirt",components:{"minecraft:container":[{slot:0,item:{id:"gone:sword"}}]}}]}"#,
        ),
    ] {
        let whole = parse_snbt(given).unwrap().0;
        let (tag, errors) = settled_from(true, kind, true, given);
        assert_eq!((tag, errors.len()), (whole.clone(), 0), "{given}");
        let (tag, errors) = settled(kind, true, given);
        assert!(tag != whole && !errors.is_empty(), "{given}");
    }
    let given =
        r#"{Item:{id:"stick",components:{"minecraft:custom_data":{id:"gone:b"},rarity:"no"}}}"#;
    assert_eq!(settled_from(true, "item", false, given).1.len(), 1);
    // Of a namespace that isn't the mod's, only the name it registered.
    for (name, kept) in [("shared:one", true), ("shared:two", false)] {
        let given = format!(r#"{{Item:{{id:"minecraft:stick",components:{{"{name}":{{}}}}}}}}"#);
        assert_eq!(settled_from(true, "item", false, &given).1.is_empty(), kept);
    }
    // The world never had a mod `other`: a pack's name, or a slip.
    let given = r#"{Item:{id:"minecraft:stick",components:{"other:x":{}}}}"#;
    assert_eq!(settled_from(true, "item", false, given).1.len(), 1);
    // What is beside it is read.
    let (tag, errors) = settled_from(
        true,
        "chest_minecart",
        false,
        r#"{Items:[{Slot:0b,id:"gone:sword",count:1},{Slot:1b,id:"minecraft:none"}]}"#,
    );
    let read = r#"{Items:[{Slot:0b,id:"gone:sword",count:1}]}"#;
    assert_eq!((tag, errors.len()), (parse_snbt(read).unwrap().0, 1));
    let (tag, _) = settled_from(
        true,
        "zombie",
        true,
        r#"{equipment:{head:{id:"gone:sword"},feet:{id:"minecraft:none"}}}"#,
    );
    let read = r#"{equipment:{head:{id:"gone:sword"}}}"#;
    assert_eq!(tag, parse_snbt(read).unwrap().0);
    let (tag, _) = settled_from(true, "item", false, r#"{Item:{id:"minecraft:none"}}"#);
    assert_eq!(tag, parse_snbt("{}").unwrap().0);
}

/// What a mod registered is read like the rest, and a stack that is whole is not built again.
#[test]
fn a_whole_stack_stays_as_it_is_written() {
    let given = r#"{Item:{id:"sample:gem",count:2b,junk:1,components:{"minecraft:lore":["a"],"!minecraft:damage":{}}}}"#;
    let (tag, errors) = settled("item", false, given);
    assert_eq!(tag, parse_snbt(given).unwrap().0);
    assert_eq!(errors, Vec::<String>::new());
}
