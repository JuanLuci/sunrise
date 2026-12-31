use super::*;
use crate::mobs::WireRides;
use crate::mobs::world::{test_player, with_prepared_test_world};

const MOB: u32 = 1;
const PLAYER: u32 = 9;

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

/// `LookAtPlayerGoal` leaves out whoever rides the mob (`EntitySelector.notRiding`), through any number of vehicles: every kind with the goal looks at a player beside it, and at one that rides another mob, but never at its own rider.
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
            assert!(!looks(vec![(PLAYER, MOB)]), "{id}: its own rider");
            assert!(
                !looks(vec![(PLAYER, 5), (5, MOB)]),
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
        ] {
            assert!(lookers.iter().any(|l| **l == *id), "{id} never looks");
        }
        println!("{} kinds look at players: {lookers:?}", lookers.len());
    });
}
