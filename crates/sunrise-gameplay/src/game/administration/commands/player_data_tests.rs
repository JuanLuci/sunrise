//! `/data get entity` on a player reads the live body (`Entity.saveWithoutId`, `FoodData.addAdditionalSaveData`).
use crate::game::native_entity_refs::tests::with_resident_game;
use sunrise_core::geometry::Vec3;
use sunrise_core::nbt::Tag;
use sunrise_sim::motion::PlayerMotion;

#[test]
#[ignore = "daily"]
fn a_players_data_follows_its_live_body() {
    with_resident_game(|game| {
        game.with_turn(|game, lp| {
            let motion = game.motion;
            lp.common
                .pl
                .player
                .set_live(PlayerMotion::new(motion, Vec3::new(8.5, 200.0, 8.5)));
            for (exhaustion, timer, frozen, glides, ticks, velocity) in [
                (0.105_f32, 7, 12, true, 10, [0.25, 0.5, -1.0]),
                (3.5, 0, 0, false, 0, [0.0, -0.0784000015258789, 0.0]),
            ] {
                lp.pl.death.death_time = ticks as u32;
                lp.common.pl.sleep_timer = ticks;
                let body = lp.common.pl.player.as_mut().unwrap();
                body.health.food.exhaustion = exhaustion;
                body.health.food.timer = timer;
                body.ticks_frozen = frozen;
                body.fall_flying = glides;
                body.ground.on_ground = !glides;
                body.health.hurt.hurt_time = ticks;
                body.velocity = Vec3::new(velocity[0], velocity[1], velocity[2]);
                let tag = game.player_nbt(lp).unwrap();
                for (key, expected) in [
                    (
                        "foodExhaustionLevel",
                        Some(Tag::Float(exhaustion.to_bits())),
                    ),
                    ("foodTickTimer", Some(Tag::Int(timer))),
                    ("TicksFrozen", (frozen > 0).then_some(Tag::Int(frozen))),
                    ("FallFlying", Some(Tag::Byte(i8::from(glides)))),
                    ("OnGround", Some(Tag::Byte(i8::from(!glides)))),
                    ("HurtTime", Some(Tag::Short(ticks as i16))),
                    ("DeathTime", Some(Tag::Short(ticks as i16))),
                    ("SleepTimer", Some(Tag::Short(ticks as i16))),
                    ("Motion", Some(sunrise_sim::save::doubles(&velocity))),
                ] {
                    assert_eq!(tag.get(key), expected.as_ref(), "{key}");
                }
            }
            lp.common.pl.player.clear();
        });
    });
}
