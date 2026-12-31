//! `AbstractHorse.aiStep` is one step for every mount of the family: the slow
//! heal for all of them, and grazing for all but the llamas (`canEatGrass`).
use super::world::with_prepared_built_test_world;
use super::*;
use crate::store::base::BaseFlags;
use std::sync::Arc;
use sunrise_core::geometry::Vec3;
use sunrise_core::random::{LegacyRandom, RandomSource};

/// Each kind and whether it grazes.
const KINDS: [(&str, bool); 9] = [
    ("minecraft:horse", true),
    ("minecraft:donkey", true),
    ("minecraft:mule", true),
    ("minecraft:skeleton_horse", true),
    ("minecraft:zombie_horse", true),
    ("minecraft:camel", true),
    ("minecraft:camel_husk", true),
    ("minecraft:llama", false),
    ("minecraft:trader_llama", false),
];

/// Every kind, grown and baby, hurt and in full health, on grass and on
/// stone, against the draws vanilla makes from the mob's own random: one in
/// 900 heals, then one in 300 starts 51 ticks of grazing. The random ends each
/// tick in vanilla's state, so no kind draws more or less than that.
#[test]
#[ignore = "daily"]
fn every_mount_heals_and_only_llamas_never_graze() {
    with_prepared_built_test_world(
        &[],
        |world, registry| {
            world
                .chunks
                .insert((0, 0), Arc::new(crate::chunk::Chunk::empty(0, 0)));
            for (x, name) in [(4, "minecraft:grass_block"), (12, "minecraft:stone")] {
                let state = registry.default_state(name).unwrap();
                world.set(x, 63, 8, state).unwrap();
            }
        },
        |w, types| {
            for (kind, grazes) in KINDS {
                for (age, hurt, grass) in [
                    (0, true, true),
                    (-24_000, true, true),
                    (0, false, true),
                    (0, true, false),
                ] {
                    let label = format!("{kind} age {age} hurt {hurt} grass {grass}");
                    let at = Vec3::new(if grass { 4.5 } else { 12.5 }, 64.0, 8.5);
                    let mut m = TestMob::new(1, Arc::new(types.types[kind].clone()), at, 0.0);
                    m.base.flags.set(BaseFlags::ON_GROUND, true);
                    m.persistent = true;
                    m.random = LegacyRandom::new(2);
                    m.extra.age = age;
                    let max = m.mob.attrs.max_health;
                    let mut health = if hurt { 1.0 } else { max };
                    m.synced.set_health(health);
                    let (mut random, mut eating) = (m.random.clone(), 0);
                    let (mut heals, mut meals) = (0, 0);
                    let mut events = Vec::new();
                    for tick in 1..=3000 {
                        equine::ai_step(&mut m.mob, &m.base, &mut m.synced, w, &mut events);
                        if random.next_int_bound(900).unwrap() == 0 {
                            health = (health + 1.0).min(max);
                            heals += 1;
                        }
                        if grazes {
                            if eating == 0 && random.next_int_bound(300).unwrap() == 0 && grass {
                                eating = 51;
                                meals += 1;
                            }
                            eating = (eating - 1).max(0);
                        }
                        assert_eq!(m.synced.health(), health, "{label} tick {tick}");
                        assert_eq!(m.extra.flag, eating > 0, "{label} tick {tick}");
                        assert_eq!(m.random.state(), random.state(), "{label} tick {tick}");
                    }
                    assert!(heals > 0, "{label} never drew a heal");
                    assert_eq!(meals > 0, grazes && grass, "{label}");
                }
            }
        },
    );
}

/// `AbstractHorse.isImmobile` and `Llama.isImmobile`: whatever eats stands still.
#[test]
#[ignore = "daily"]
fn every_mount_stands_still_while_it_eats() {
    with_prepared_built_test_world(
        &[],
        |_, _| {},
        |_, types| {
            for (kind, _) in KINDS {
                let at = Vec3::new(4.5, 64.0, 8.5);
                let mut m = TestMob::new(1, Arc::new(types.types[kind].clone()), at, 0.0);
                assert!(!equine::immobile(&m), "{kind}");
                m.extra.flag = true;
                assert!(equine::immobile(&m), "{kind}");
            }
        },
    );
}

/// `AbstractHorse.playStepSound` asks `isVehicle`: a mob on its back makes a horse walk on wood for five steps and gallop every third after them, as a player does. Only a `Horse` draws for its breath, and donkeys and mules never gallop.
#[test]
#[ignore = "daily"]
fn a_horse_gallops_with_a_mob_on_its_back_too() {
    with_prepared_built_test_world(
        &[],
        |world, registry| {
            world
                .chunks
                .insert((0, 0), Arc::new(crate::chunk::Chunk::empty(0, 0)));
            let stone = registry.default_state("minecraft:stone").unwrap();
            world.set(8, 63, 8, stone).unwrap();
        },
        |w, types| {
            let stone = w.world.block(8, 63, 8);
            for (kind, _) in KINDS.into_iter().take(5) {
                let gallops = !matches!(kind, "minecraft:donkey" | "minecraft:mule");
                for rider in ["none", "mob", "player"] {
                    let label = format!("{kind}, rider {rider}");
                    let rides = WireRides(if rider == "none" {
                        vec![]
                    } else {
                        vec![(9, 1)]
                    });
                    let mut w = w.clone();
                    w.rides = &rides;
                    let at = Vec3::new(8.5, 64.0, 8.5);
                    let mut m = TestMob::new(1, Arc::new(types.types[kind].clone()), at, 0.0);
                    m.rider = (rider == "player").then(equine::Rider::default);
                    m.random = LegacyRandom::new(3);
                    let mut random = m.random.clone();
                    for step in 1..=60 {
                        let mut events = Vec::new();
                        equine::play_step(&mut m.mob, &m.base, &w, [8, 63, 8], stone, &mut events);
                        let heard: Vec<_> = events
                            .iter()
                            .filter_map(|e| match e {
                                MobEvent::Sound(name, ..) => Some(*name),
                                _ => None,
                            })
                            .collect();
                        let mut expected = Vec::new();
                        if rider == "none" || !gallops {
                            expected.push("entity.horse.step");
                        } else if step <= 5 {
                            expected.push("entity.horse.step_wood");
                        } else if step % 3 == 0 {
                            expected.push("entity.horse.gallop");
                            if kind == "minecraft:horse" && random.next_int_bound(10).unwrap() == 0
                            {
                                expected.push("entity.horse.breathe");
                            }
                        }
                        assert_eq!(heard, expected, "{label}, step {step}");
                        assert_eq!(m.random.state(), random.state(), "{label}, step {step}");
                    }
                }
            }
        },
    );
}

/// `RunAroundLikeCrazyGoal` throws the rider before the rest of the tick: that same tick the mount steps and grazes as one with nobody on its back. Another mount's throw changes nothing.
#[test]
#[ignore = "daily"]
fn a_mount_that_threw_its_rider_is_free_for_the_rest_of_the_tick() {
    with_prepared_built_test_world(
        &[],
        |world, registry| {
            world
                .chunks
                .insert((0, 0), Arc::new(crate::chunk::Chunk::empty(0, 0)));
            let stone = registry.default_state("minecraft:stone").unwrap();
            world.set(8, 63, 8, stone).unwrap();
        },
        |w, types| {
            let stone = w.world.block(8, 63, 8);
            let rides = WireRides(vec![(9, 1)]);
            let mut w = w.clone();
            w.rides = &rides;
            for (kind, grazes) in KINDS {
                for (thrown, free) in [(None, false), (Some(1), true), (Some(2), false)] {
                    let label = format!("{kind}, thrown off {thrown:?}");
                    let at = Vec3::new(8.5, 64.0, 8.5);
                    let mut m = TestMob::new(1, Arc::new(types.types[kind].clone()), at, 0.0);
                    m.random = LegacyRandom::new(3);
                    let mut random = m.random.clone();
                    let mut events: Vec<_> = thrown
                        .map(|mob| MobEvent::Buck {
                            mob,
                            from: at,
                            yaw: 0.0,
                        })
                        .into_iter()
                        .collect();
                    equine::ai_step(&mut m.mob, &m.base, &mut m.synced, &w, &mut events);
                    random.next_int_bound(900).unwrap();
                    if grazes && free {
                        random.next_int_bound(300).unwrap();
                    }
                    assert_eq!(m.random.state(), random.state(), "{label}");
                    if equine::hoof_steps(m.species()) {
                        equine::play_step(&mut m.mob, &m.base, &w, [8, 63, 8], stone, &mut events);
                        let plain = events
                            .iter()
                            .any(|e| matches!(e, MobEvent::Sound("entity.horse.step", ..)));
                        let mule = matches!(kind, "minecraft:donkey" | "minecraft:mule");
                        assert_eq!(plain, free || mule, "{label}");
                    }
                }
            }
        },
    );
}
