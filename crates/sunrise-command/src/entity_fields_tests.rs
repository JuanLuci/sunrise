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
        owned: &|_| false,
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
        owned: &|_| false,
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

/// What `drop_unread` leaves of `given`, in a world that misses the mods `away`.
fn read(kind: &str, had: bool, away: &[&str], given: &str) -> Tag {
    let away: Vec<String> = away.iter().map(|name| (*name).into()).collect();
    let registries = Registries::default();
    let known = Known {
        registries: &registries,
        item: &|_| true,
        had: &|_, _| had,
        away: &away,
        owned: &|name| name.starts_with("here:"),
    };
    let mut tag = parse_snbt(given).unwrap().0;
    drop_unread(kind, &mut tag, &known);
    tag
}

#[test]
fn a_vanilla_entity_keeps_only_the_fields_it_reads() {
    let given = r#"{id:"a",Pos:[0d,0d,0d],data:{a:1},Tags:["t"],Passengers:[],zz:1b,"other:x":1,"minecraft:x":1,Age:3,Color:2b,Items:[],"é":1}"#;
    let common = r#"id:"a",Pos:[0d,0d,0d],data:{a:1},Tags:["t"],Passengers:[]"#;
    for (kind, own) in [
        ("marker", ""),
        ("cow", ",Age:3"),
        ("sheep", ",Age:3,Color:2b"),
        ("oak_chest_boat", ",Items:[]"),
        ("bamboo_raft", ""),
        ("item", ",Age:3"),
    ] {
        let whole = parse_snbt(&format!("{{{common}{own}}}")).unwrap().0;
        // Not even from the world's files.
        for had in [false, true] {
            assert_eq!(
                read(&format!("minecraft:{kind}"), had, &[], given),
                whole,
                "{kind}"
            );
        }
    }
}

#[test]
fn a_field_of_a_mod_or_of_sunrises_own_stays() {
    for given in [
        r#"{"here:level":3}"#,
        r#"{"gone:level":3}"#,
        r#"{"sunrise:attachments":{},"neoforge:attachments":{},"sunrise:finalize":1b}"#,
    ] {
        let whole = parse_snbt(given).unwrap().0;
        assert_eq!(read("minecraft:cow", false, &["gone"], given), whole);
    }
    let lifetime = parse_snbt("{Lifespan:9}").unwrap().0;
    assert_eq!(read("minecraft:item", false, &[], "{Lifespan:9}"), lifetime);
    let nothing = parse_snbt("{}").unwrap().0;
    assert_eq!(read("minecraft:cow", false, &[], "{Lifespan:9}"), nothing);
    // Once the mod is no longer missed, nor is its field kept.
    assert_eq!(
        read("minecraft:cow", true, &[], r#"{"gone:level":3}"#),
        nothing
    );
}

/// While a mod is away, a field without a namespace may be its own; one given now is nobody's.
#[test]
fn a_saved_field_nobody_can_place_waits_for_the_mod_that_is_away() {
    let given = "{Level:3}";
    let whole = parse_snbt(given).unwrap().0;
    assert_eq!(read("minecraft:cow", true, &["gone"], given), whole);
    let nothing = parse_snbt("{}").unwrap().0;
    assert_eq!(read("minecraft:cow", false, &["gone"], given), nothing);
}

/// Only its mod knows what a mod's own type reads.
#[test]
fn an_entity_of_a_mod_keeps_every_field() {
    let given = "{zz:1b,Level:3}";
    let whole = parse_snbt(given).unwrap().0;
    for kind in ["here:wolf", "gone:wolf", "minecraft:not_a_type"] {
        assert_eq!(read(kind, false, &[], given), whole, "{kind}");
    }
}

#[test]
fn zz_time() {
    let given = r#"{id:"minecraft:cow",Pos:[0d,0d,0d],Motion:[0d,0d,0d],Rotation:[0f,0f],fall_distance:0d,Fire:-1s,Air:300s,OnGround:1b,Invulnerable:0b,PortalCooldown:0,UUID:[I;1,2,3,4],Health:10f,HurtTime:0s,HurtByTimestamp:0,DeathTime:0s,AbsorptionAmount:0f,attributes:[],FallFlying:0b,Brain:{memories:{}},CanPickUpLoot:0b,PersistenceRequired:0b,drop_chances:{},LeftHanded:0b,Age:0,ForcedAge:0,InLove:0,variant:"minecraft:temperate",sound_variant:"minecraft:classic"}"#;
    let registries = Registries::default();
    let known = Known {
        registries: &registries,
        item: &|_| true,
        had: &|_, _| true,
        away: &[],
        owned: &|_| false,
    };
    let mut tag = parse_snbt(given).unwrap().0;
    let n = 200_000u32;
    let whole = tag.clone();
    for _ in 0..3 {
        let t = std::time::Instant::now();
        for _ in 0..n {
            drop_unread("minecraft:cow", std::hint::black_box(&mut tag), &known);
        }
        let a = t.elapsed() / n;
        let t = std::time::Instant::now();
        for _ in 0..n {
            settle("minecraft:cow", true, std::hint::black_box(&mut tag), &known);
        }
        let b = t.elapsed() / n;
        let t = std::time::Instant::now();
        for _ in 0..n {
            std::hint::black_box(whole.clone());
        }
        println!("ZZTIME drop {a:?} settle {b:?} one copy {:?}", t.elapsed() / n);
    }
    assert_eq!(tag, whole);
    panic!("ZZTIME end");
}
