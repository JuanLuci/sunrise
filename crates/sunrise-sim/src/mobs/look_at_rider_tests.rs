use super::*;
use crate::mobs::WireRides;
use crate::mobs::world::{test_player, with_prepared_test_world};

const MOB: u32 = 1;
const PLAYER: u32 = 9;
/// The kinds that use the goal in place of a brain's look.
const BRAINS: [&str; 8] = [
    "minecraft:piglin",
    "minecraft:piglin_brute",
    "minecraft:hoglin",
    "minecraft:zoglin",
    "minecraft:frog",
    "minecraft:goat",
    "minecraft:armadillo",
    "minecraft:allay",
];

/// Whether one of the mob's own goals that look at a player picks the player standing on it. One try in fifty is made, so 2000 always hit.
fn looks_at_player(m: &mut TestMob, w: &MobWorld) -> bool {
    let mut goals = std::mem::take(&mut m.mob.ai.goals);
    let mut damage = crate::health::TestLevel::new(0);
    let mut events = Vec::new();
    let mut cx = Cx {
        base: &mut m.base,
        synced: &mut m.synced,
        w,
        level: &mut damage.level(),
        events: &mut events,
    };
    let looks = goals
        .goals
        .iter_mut()
        .filter(|g| g.goal.name().starts_with("LookAtPlayer") || g.goal.name() == "InteractGoal")
        .any(|g| (0..2000).any(|_| g.goal.can_use(&mut m.mob, &mut cx)));
    m.mob.ai.goals = goals;
    looks
}

/// `LookAtPlayerGoal` leaves out whoever rides the mob (`EntitySelector.notRiding`), through any number of vehicles: every kind with the goal looks at a player beside it, and at one that rides another mob, but never at its own rider. A kind that thinks with a brain keeps the brain's rule: piglins and brutes leave out only who sits on them, the others nobody.
#[test]
#[ignore = "daily"]
fn no_mob_looks_at_the_player_on_its_back() {
    with_prepared_test_world(&[], |w, types| {
        let mut kinds: Vec<_> = types.types.keys().cloned().collect();
        kinds.sort();
        let mut lookers = Vec::new();
        for id in kinds {
            let looks = |rides: Vec<(u32, u32)>| {
                let rides = WireRides(rides);
                let mut w = w.clone();
                let at = Vec3::new(0.5, 65.0, 0.5);
                w.player = Some(test_player(at));
                w.player_identity = Some(([1, 2, 3, 4], PLAYER));
                w.rides = &rides;
                let kind = Arc::new(types.types[&id].clone());
                let mut m = TestMob::new(MOB, kind, Vec3::new(0.5, 64.0, 0.5), 0.0);
                m.base.flags.set(BaseFlags::ON_GROUND, true);
                m.mob.ai.goals.clear();
                crate::mobs::ai::register(&mut m.mob);
                looks_at_player(&mut m, &w)
            };
            if !looks(vec![]) {
                continue;
            }
            assert!(looks(vec![(PLAYER, 5)]), "{id}: the player rides another");
            let brain = BRAINS.contains(&&*id);
            assert_eq!(
                looks(vec![(PLAYER, MOB)]),
                brain && !id.contains("piglin"),
                "{id}: its own rider"
            );
            assert_eq!(
                looks(vec![(PLAYER, 5), (5, MOB)]),
                brain,
                "{id}: the rider of its rider"
            );
            lookers.push(id);
        }
        for id in [
            "minecraft:horse",
            "minecraft:llama",
            "minecraft:pig",
            "minecraft:strider",
            "minecraft:fox",
            "minecraft:panda",
            "minecraft:cat",
            "minecraft:zombie",
            "minecraft:wandering_trader",
            "minecraft:wither",
        ]
        .into_iter()
        .chain(BRAINS)
        {
            assert!(lookers.iter().any(|l| **l == *id), "{id} never looks");
        }
        println!("{} kinds look at players: {lookers:?}", lookers.len());
    });
}

/// A ridden strider looks at another strider, then a second player comes and its look at players takes over: that look goes on after the rider got off, as the tick keeps holding the second player for it.
#[test]
#[ignore = "daily"]
fn a_look_past_the_rider_that_replaces_a_look_at_a_mob_outlives_the_ride() {
    use crate::mobs::player_selection::{PlayerSelection, TickPlayer};
    const OTHER: u32 = 20;
    with_prepared_test_world(&[], |w, types| {
        let kind = Arc::new(types.types["minecraft:strider"].clone());
        let strider = |id, x| TestMob::new(id, kind.clone(), Vec3::new(x, 64.0, 0.5), 0.0);
        let player = |entity_id: u32, x: f64| TickPlayer {
            entity_id,
            connection: Some(entity_id),
            view: test_player(Vec3::new(x, 64.0, 0.5)),
        };
        let (ridden, free) = (WireRides(vec![(PLAYER, MOB)]), WireRides(vec![]));
        let near = strider(2, 3.5);
        let seen = [near.mob.seen(
            &near.base,
            near.synced.read(),
            &free,
            None,
            &crate::items::Items::empty(),
        )];
        let alone = PlayerSelection::new(vec![player(PLAYER, 0.5)], Some(PLAYER)).unwrap();
        let both = |sees| {
            PlayerSelection::new(vec![player(PLAYER, 0.5), player(OTHER, 2.5)], Some(sees)).unwrap()
        };
        let (riding, off) = (both(PLAYER), both(OTHER));
        let mut m = strider(MOB, 0.5);
        m.mob.ai.goals.clear();
        let mut goals = GoalSelector::default();
        goals.add(8, LookAtPlayer::new(8.0).probability(1.0));
        goals.add(9, LookAtPlayer::mobs(8.0).probability(1.0));
        let mut damage = crate::health::TestLevel::new(0);
        let mut events = Vec::new();
        for (step, players, rides, running) in [
            ("alone", &alone, &ridden, [false, true]),
            ("a player comes", &both(PLAYER), &ridden, [true, false]),
            ("the look goes on", &riding, &ridden, [true, false]),
            ("the rider is off", &off, &free, [true, false]),
        ] {
            let mut w = w.clone();
            w.others = &seen;
            w.player_selection = Some(players);
            w.rides = rides;
            m.mob.ai.seen_cache.clear();
            let mut cx = Cx {
                base: &mut m.base,
                synced: &mut m.synced,
                w: &w,
                level: &mut damage.level(),
                events: &mut events,
            };
            goals.tick(&mut m.mob, &mut cx);
            let runs: Vec<_> = goals.goals.iter().map(|g| g.running).collect();
            assert_eq!(runs, running, "{step}");
            assert_eq!(
                crate::mobs::tame::reads_another_player(&m.mob, None, std::iter::empty(), |_| {
                    false
                }),
                running[0],
                "{step}: the tick needs the other player"
            );
        }
    });
}

/// `ServerLevel.getNearestPlayer` with the goal's conditions: past its rider the mob looks at the nearest other player, and the tick still sees the rider.
#[test]
#[ignore = "daily"]
fn a_ridden_mob_looks_at_the_nearest_other_player() {
    use crate::mobs::player_selection::{PlayerSelection, TickPlayer};
    with_prepared_test_world(&[], |w, types| {
        let kind = Arc::new(types.types["minecraft:horse"].clone());
        // (entity id, distance) of the others, and the one looked at.
        for (others, expected) in [
            (vec![], None),
            (vec![(20, 3.0)], Some(20)),
            (vec![(20, 5.0), (21, 2.0)], Some(21)),
            (vec![(20, 9.0)], None),
        ] {
            let player = |entity_id: u32, x: f64| TickPlayer {
                entity_id,
                connection: Some(entity_id),
                view: test_player(Vec3::new(x, 64.0, 0.5)),
            };
            let mut players = vec![player(PLAYER, 0.5)];
            players.extend(others.iter().map(|&(id, away)| player(id, 0.5 + away)));
            let selection = PlayerSelection::new(players.clone(), Some(PLAYER)).unwrap();
            let rides = WireRides(vec![(PLAYER, MOB)]);
            let mut w = w.clone();
            w.player_selection = Some(&selection);
            w.rides = &rides;
            let mut m = TestMob::new(MOB, kind.clone(), Vec3::new(0.5, 64.0, 0.5), 0.0);
            let mut damage = crate::health::TestLevel::new(0);
            let mut cx = Cx {
                base: &mut m.base,
                synced: &mut m.synced,
                w: &w,
                level: &mut damage.level(),
                events: &mut Vec::new(),
            };
            let mut goal = LookAtPlayer::new(6.0).probability(1.0);
            assert_eq!(
                goal.can_use(&mut m.mob, &mut cx),
                expected.is_some(),
                "{others:?}"
            );
            assert_eq!(goal.look_at, expected.map(Who::Mob), "{others:?}");
            if let Some(id) = expected {
                goal.start(&mut m.mob, &mut cx);
                assert!(goal.can_continue(&mut m.mob, &mut cx), "{others:?}");
                let at = selection.get(id).unwrap().view.position;
                assert_eq!(goal.look_target(&w).map(|(p, _)| p), Some(at));
                // The other player comes closer than the rider, or the rider gets off: the tick now sees the other one, and still holds them by their id.
                let needs = |m: &Mob| {
                    crate::mobs::tame::reads_another_player(m, None, std::iter::empty(), |_| false)
                };
                assert!(needs(&m.mob), "{others:?}");
                let nearer = PlayerSelection::new(players, Some(id)).unwrap();
                let free = WireRides(vec![]);
                let mut after = w.clone();
                after.player_selection = Some(&nearer);
                after.rides = &free;
                cx.w = &after;
                assert!(goal.can_continue(&mut m.mob, &mut cx), "{others:?}");
                assert_eq!(goal.look_target(&after).map(|(p, _)| p), Some(at));
                goal.stop(&mut m.mob, &mut cx);
                assert!(!needs(&m.mob), "{others:?}");
            }
            assert_eq!(selection.selected().unwrap().entity_id, PLAYER);
            assert!(!selection.has_switched());
        }
    });
}
