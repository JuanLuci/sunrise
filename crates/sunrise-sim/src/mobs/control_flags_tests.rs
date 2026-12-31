use super::goals::{JUMP, LOOK, MOVE};
use super::world::with_prepared_test_world;
use super::*;

/// The mobs with a brain whose `registerGoals`, inherited ones included, adds nothing in the 26.3 server jar.
const WITHOUT_GOALS: [&str; 19] = [
    "minecraft:allay",
    "minecraft:armadillo",
    "minecraft:axolotl",
    "minecraft:breeze",
    "minecraft:camel",
    "minecraft:camel_husk",
    "minecraft:copper_golem",
    "minecraft:creaking",
    "minecraft:frog",
    "minecraft:goat",
    "minecraft:hoglin",
    "minecraft:nautilus",
    "minecraft:piglin",
    "minecraft:piglin_brute",
    "minecraft:sniffer",
    "minecraft:villager",
    "minecraft:warden",
    "minecraft:zoglin",
    "minecraft:zombie_nautilus",
];

/// `Mob.tick` runs `updateControlFlags` on every fifth tick of the mob: for every kind, with AI and without, a mob that gets on takes the goals away only then, and they come back only on such a tick after it got off. A kind that thinks with a brain has no goals to lose, and its stroll goes on: here its brain adds none, or its goals say that they stand in for it.
#[test]
#[ignore = "daily"]
fn a_mob_rider_takes_the_goals_of_every_kind_on_every_fifth_tick() {
    const VEHICLE: u32 = 1;
    const RIDER: u32 = 2;
    let own = MOVE | JUMP | LOOK;
    with_prepared_test_world(&[], |w, types| {
        let kind = |id: &str| Arc::new(types.types[id].clone());
        let at = Vec3::new(0.5, 64.0, 0.5);
        let rider = TestMob::new(RIDER, kind("minecraft:zombie"), at, 0.0);
        let (ridden, free) = (WireRides(vec![(RIDER, VEHICLE)]), WireRides(vec![]));
        let seen = [rider.mob.seen(
            &rider.base,
            rider.synced.read(),
            &ridden,
            None,
            &crate::items::Items::empty(),
        )];
        for id in WITHOUT_GOALS {
            assert!(types.types.contains_key(id), "{id}");
        }
        for id in types.types.keys() {
            for no_ai in [false, true] {
                let mut m = TestMob::new(VEHICLE, kind(id), at, 0.0);
                m.synced.set_no_ai(no_ai);
                let brain = WITHOUT_GOALS.contains(&id.as_str());
                assert_eq!(
                    m.ai.goals.stands_in_for_brain(),
                    brain && !m.ai.goals.is_empty(),
                    "{id}"
                );
                if brain && m.ai.goals.is_empty() {
                    continue;
                }
                let mut damage = crate::health::TestLevel::new(0);
                let mut events = Vec::new();
                for tick in 1..=20 {
                    let on = (3..8).contains(&tick) || tick >= 14;
                    let w = MobWorld {
                        rides: if on { &ridden } else { &free },
                        passenger_objects: &seen,
                        ..w.clone()
                    };
                    m.base.tick_count = tick;
                    ai::finish_tick(
                        &mut m.mob,
                        &mut m.base,
                        &mut m.synced,
                        &w,
                        &mut damage.level(),
                        &mut events,
                        None,
                    );
                    assert_eq!(
                        riders::holds_stroll(&m.mob, &m.base, m.synced.read(), &w),
                        on && !no_ai && !brain,
                        "{id}, NoAI {no_ai}, tick {tick}"
                    );
                    let taken = !no_ai && !brain && ((5..10).contains(&tick) || tick >= 15);
                    assert_eq!(
                        m.ai.goals.disabled & own,
                        if taken { own } else { 0 },
                        "{id}, NoAI {no_ai}, tick {tick}"
                    );
                }
            }
        }
    });
}
