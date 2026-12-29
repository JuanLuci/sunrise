use super::*;
use sunrise_core::nbt::parse_snbt;

fn settled(kind: &str, living: bool, given: &str) -> (Tag, Vec<String>) {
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

/// What a mod registered is read like the rest, and a stack that is whole is not built again.
#[test]
fn a_whole_stack_stays_as_it_is_written() {
    let given = r#"{Item:{id:"sample:gem",count:2b,junk:1,components:{"minecraft:lore":["a"],"!minecraft:damage":{}}}}"#;
    let (tag, errors) = settled("item", false, given);
    assert_eq!(tag, parse_snbt(given).unwrap().0);
    assert_eq!(errors, Vec::<String>::new());
}
