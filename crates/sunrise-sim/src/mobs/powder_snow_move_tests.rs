use super::{MobTypes, TestMob};
use crate::mobs::world::with_built_test_world;
use std::sync::Arc;
use sunrise_core::geometry::Vec3;

fn fixture(block: &str, f: impl FnOnce(&super::MobWorld<'_>, &MobTypes)) {
    fixture_with(block, "minecraft:air", f);
}

/// `block` with a two high wall of `wall` east of it.
fn fixture_with(block: &str, wall: &str, f: impl FnOnce(&super::MobWorld<'_>, &MobTypes)) {
    assert!(
        with_built_test_world(
            &[],
            |world, registry| {
                let stone = registry.default_state("minecraft:stone").unwrap();
                for cx in -1..1 {
                    for cz in -1..1 {
                        world
                            .chunks
                            .insert((cx, cz), Arc::new(crate::chunk::Chunk::empty(cx, cz)));
                    }
                }
                for x in -4..4 {
                    for z in -4..4 {
                        world.set(x, 63, z, stone).unwrap();
                    }
                }
                world
                    .set(0, 64, 0, registry.default_state(block).unwrap())
                    .unwrap();
                for y in 64..66 {
                    world
                        .set(1, y, 0, registry.default_state(wall).unwrap())
                        .unwrap();
                }
            },
            |w, types| f(w, types)
        ),
        "vanilla test resources required"
    );
}

fn mob(types: &MobTypes, id: &str, y: f64) -> TestMob {
    let mut mob = TestMob::new(
        1,
        Arc::new(types.types[id].clone()),
        Vec3::new(0.5, y, 0.5),
        0.0,
    );
    super::ai::register(&mut mob.mob);
    mob
}

#[test]
#[ignore = "daily"]
fn powder_snow_move_standing_and_sinking() {
    fixture("minecraft:powder_snow", |w, types| {
        for (id, boots, stands) in [
            ("minecraft:fox", false, true),
            ("minecraft:rabbit", false, true),
            ("minecraft:zombie", true, true),
            ("minecraft:cow", false, false),
            ("minecraft:zombie", false, false),
        ] {
            let mut mob = mob(types, id, 65.0);
            if boots {
                mob.extra.set_slot_stack(
                    sunrise_items::equipment::FEET,
                    Some(crate::items::ItemStack::new("minecraft:leather_boots", 1)),
                );
            }
            let mut test_level = crate::health::TestLevel::new(42);
            let mut events = Vec::new();
            for _ in 0..20 {
                mob.mob.travel(
                    &mut mob.base,
                    &mut mob.synced,
                    w,
                    &mut test_level.level(),
                    Vec3::ZERO,
                    &mut events,
                );
            }
            if stands {
                assert_eq!(mob.base.position().y, 65.0, "{id}, boots={boots}");
            } else {
                assert!(
                    mob.base.position().y < 65.0,
                    "{id}: {}",
                    mob.base.position().y
                );
            }
        }
    });
}

/// A mob that walks on powder snow climbs out of it against a wall.
#[test]
#[ignore = "daily"]
fn powder_snow_move_climbs_a_wall() {
    fixture_with("minecraft:powder_snow", "minecraft:stone", |w, types| {
        for (id, boots, was_inside, climbs) in [
            ("minecraft:zombie", true, true, true),
            ("minecraft:endermite", false, true, true),
            ("minecraft:zombie", false, true, false),
            ("minecraft:zombie", true, false, false),
        ] {
            let mut mob = mob(types, id, 64.0);
            if boots {
                mob.extra.set_slot_stack(
                    sunrise_items::equipment::FEET,
                    Some(crate::items::ItemStack::new("minecraft:leather_boots", 1)),
                );
            }
            mob.mob.was_in_powder_snow = was_inside;
            mob.base.velocity = Vec3::new(0.6, 0.0, 0.0);
            let mut test_level = crate::health::TestLevel::new(42);
            mob.mob.travel(
                &mut mob.base,
                &mut mob.synced,
                w,
                &mut test_level.level(),
                Vec3::ZERO,
                &mut Vec::new(),
            );
            let case = format!("{id}, boots={boots}, was inside={was_inside}");
            assert!(mob.mob.ground.horizontal_collision, "{case}");
            // (0.2 - gravity) * drag, or gravity alone.
            let rise = if climbs { 0.2 } else { 0.0 };
            let expected = (rise - 0.08) * 0.98;
            assert!(
                (mob.base.velocity.y - expected).abs() < 1.0e-6,
                "{case}: {}",
                mob.base.velocity.y
            );
        }
    });
}

#[test]
#[ignore = "daily"]
fn powder_snow_move_landing() {
    fixture("minecraft:powder_snow", |w, types| {
        let mut mob = mob(types, "minecraft:pig", 70.0);
        let mut test_level = crate::health::TestLevel::new(42);
        let mut events = Vec::new();
        for _ in 0..40 {
            mob.mob.travel(
                &mut mob.base,
                &mut mob.synced,
                w,
                &mut test_level.level(),
                Vec3::ZERO,
                &mut events,
            );
            if mob
                .base
                .flags
                .contains(crate::store::base::BaseFlags::ON_GROUND)
            {
                assert_eq!(mob.base.position().y, 64.0 + f64::from(0.9f32));
                return;
            }
        }
        panic!("pig never landed");
    });
}

/// Vanilla 26.3 returns SHAPE_STABLE above scaffolding, including while holding it.
#[test]
#[ignore = "daily"]
fn powder_snow_move_main_hand_scaffolding() {
    fixture("minecraft:scaffolding", |w, types| {
        let mut mob = mob(types, "minecraft:zombie", 65.0);
        mob.extra
            .set_main_hand(Some(Arc::from("minecraft:scaffolding")));
        let mut test_level = crate::health::TestLevel::new(42);
        let mut events = Vec::new();
        for _ in 0..20 {
            mob.mob.travel(
                &mut mob.base,
                &mut mob.synced,
                w,
                &mut test_level.level(),
                Vec3::ZERO,
                &mut events,
            );
        }
        assert_eq!(mob.base.position().y, 65.0);
        assert!(
            mob.mob
                .collision_subject(
                    &mob.base,
                    w.items.map(|items| items.entity_type_tags.as_ref())
                )
                .main_hand
                .unwrap()
                .is_item("minecraft:scaffolding")
        );
    });
}
