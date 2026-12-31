//! Block rules over tags bound after the tables were loaded.
use super::tests::{Fixture, World, fixture, isolated_fixture};
use super::*;

type Names = std::collections::BTreeMap<String, Vec<String>>; // LOOKUP

/// The prepared tags by name, as a world's own tags arrive.
fn names(b: &Behaviours) -> Names {
    let members = |set: &data::BlockSet| {
        (0..b.table.block_count())
            .map(|id| BlockId(id as u16))
            .filter(|block| set.contains(*block))
            .map(|block| b.table.info(block).name.to_string())
            .collect()
    };
    let tags = b.prepared_tags.all.iter(); // ORDER-FREE: collected into a sorted map
    tags.map(|(tag, set)| (tag.clone(), members(set))).collect()
}

fn add(tags: &mut Names, tag: &str, block: &str) {
    let members = tags.entry(format!("minecraft:{tag}")).or_default();
    members.push(format!("minecraft:{block}"));
}

#[test]
#[ignore = "daily"]
fn tags_with_the_prepared_members_build_nothing() {
    let b = &fixture().behaviours;
    let mut tags = names(b);
    assert!(b.with_block_tags(&tags).is_none());
    // The class tags are ours, and an empty tag is as good as none.
    tags.insert("sunrise:class/block".into(), vec!["minecraft:stone".into()]);
    tags.insert("pack:empty".into(), Vec::new());
    assert!(b.with_block_tags(&tags).is_none());
    add(&mut tags, "climbable", "stone");
    assert!(b.with_block_tags(&tags).is_some());
}

#[test]
#[ignore = "daily"]
fn every_block_rule_reads_the_tags_bound_last() {
    let old = fixture();
    let mut new = isolated_fixture();
    let mut tags = names(&new.behaviours);
    for (tag, block) in [
        ("supports_sugar_cane", "gold_block"),
        ("supports_melon_stem", "gold_block"),
        ("supports_crimson_fungus", "gold_block"),
        ("prevents_nearby_leaf_decay", "gold_block"),
        ("copper_chests", "chest"),
    ] {
        add(&mut tags, tag, block);
    }
    tags.remove("minecraft:supports_cactus");
    new.behaviours = new.behaviours.with_block_tags(&tags).unwrap();
    let stands = |f: &Fixture, plant: &str, ground: &str| {
        let mut w = World::new(f);
        let pos = BlockPos::new(0, 65, 0);
        w.put(BlockPos::new(0, 64, 0), w.id(ground, &[]));
        w.put(BlockPos::new(1, 64, 0), w.id("water", &[]));
        let plant = w.id(plant, &[]);
        w.b().can_survive(&mut w.level, &mut w.ticks, pos, plant)
    };
    for plant in ["sugar_cane", "melon_stem", "crimson_fungus"] {
        assert!(!stands(old, plant, "gold_block"), "{plant}");
        assert!(stands(&new, plant, "gold_block"), "{plant}");
    }
    assert!(stands(old, "cactus", "sand"));
    assert!(!stands(&new, "cactus", "sand"), "the tag is gone");

    for (f, distance, keeps) in [(old, 7, false), (&new, 0, true)] {
        let w = World::new(f);
        let id = |name| w.id(name, &[]);
        let gold = id("gold_block").0 as usize;
        assert_eq!(w.b().tags.leaf_distances[gold], distance);
        let (chest, copper) = (id("chest"), id("copper_chest"));
        assert_eq!(w.b().keeps_block_entity(chest, copper), keeps);
    }
}

/// What the open world installs reaches the tables with its tags and those without.
#[test]
#[ignore = "daily"]
fn the_open_worlds_slots_are_shared() {
    let Fixture {
        behaviours: prepared,
        ..
    } = isolated_fixture();
    let mut tags = names(&prepared);
    add(&mut tags, "climbable", "stone");
    let bound = prepared.with_block_tags(&tags).unwrap();
    prepared.set_block_maps(Some(Default::default()));
    assert!(bound.block_maps().is_some());
    bound.set_block_maps(None);
    assert!(prepared.block_maps().is_none());
}
