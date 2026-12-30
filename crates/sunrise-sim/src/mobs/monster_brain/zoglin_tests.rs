//! A zoglin's answer to a blow and the rhythm of its own blows.
use super::*;
use crate::mobs::world::{test_player, with_test_world};
use std::sync::Arc;

fn zoglin(types: &crate::mobs::MobTypes) -> crate::mobs::TestMob {
    let kind = Arc::new(types.types["minecraft:zoglin"].clone());
    let mut mob = crate::mobs::TestMob::new(7, kind, Vec3::new(0.5, 64.0, 0.5), 0.0);
    init(&mut mob.mob, 7);
    mob
}

#[test]
#[ignore = "daily"]
fn a_zoglin_turns_on_who_hit_it_for_200_ticks() {
    assert!(
        with_test_world(&[], |world, types| {
            // Far out of its follow range.
            let mut world = world.clone();
            world.player = Some(test_player(Vec3::new(40.5, 64.0, 0.5)));
            let mut mob = zoglin(types);
            mem(&mut mob.mob).cant_reach_walk_target_since.set(3);
            note_hit(&mut mob.mob, &mob.base, Some(Who::Player));
            assert_eq!(attack_target(&mob.mob), None, "it answers on its next tick");
            zoglin_answers(&mut mob.mob, &mob.base, &world);
            let mm = mem_ref(&mob.mob);
            assert_eq!(mm.attack_target.value(), Some(Who::Player));
            assert_eq!(mm.attack_target.ttl(), 200);
            assert!(!mm.cant_reach_walk_target_since.present());

            // Who it may not attack is no target.
            let mut spared = test_player(Vec3::new(4.5, 64.0, 0.5));
            spared.creative = true;
            spared.invulnerable = true;
            world.player = Some(spared);
            let mut mob = zoglin(types);
            note_hit(&mut mob.mob, &mob.base, Some(Who::Player));
            zoglin_answers(&mut mob.mob, &mob.base, &world);
            assert_eq!(attack_target(&mob.mob), None);
        }),
        "prepared entity resources are required"
    );
}

#[test]
#[ignore = "daily"]
fn a_baby_zoglin_strikes_more_often() {
    assert!(
        with_test_world(&[], |world, types| {
            let mut world = world.clone();
            world.player = Some(test_player(Vec3::new(1.5, 64.0, 0.5)));
            for baby in [false, true] {
                let mut mob = zoglin(types);
                if baby {
                    crate::mobs::finalize::set_baby(
                        &mut mob.mob,
                        &mut mob.base,
                        &mut mob.synced,
                        true,
                    );
                }
                let mm = mem(&mut mob.mob);
                mm.attack_target.set(Who::Player);
                mm.visible_mobs.set(super::super::villager_brain::Visible {
                    list: vec![Who::Player],
                    cache: Vec::new(),
                });
                let mut level = crate::health::TestLevel::new(0);
                let mut events = Vec::new();
                let mut cx = Bx {
                    base: &mut mob.base,
                    synced: &mut mob.synced,
                    w: &world,
                    level: &mut level.level(),
                    events: &mut events,
                    now: 0,
                };
                let mut adult = B::MeleeAttack(false, Striker::AdultZoglin);
                let mut small = B::MeleeAttack(false, Striker::BabyZoglin);
                assert_eq!(adult.try_start(&mut mob.mob, &mut cx), !baby);
                assert_eq!(small.try_start(&mut mob.mob, &mut cx), baby);
                let cooling = &mem_ref(&mob.mob).attack_cooling_down;
                assert_eq!(cooling.ttl(), if baby { 15 } else { 40 });
            }
        }),
        "prepared entity resources are required"
    );
}
