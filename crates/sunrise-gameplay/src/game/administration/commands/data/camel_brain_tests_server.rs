//! `/data` on a camel or a happy ghast makes its brain again (`LivingEntity.readAdditionalSaveData`).
use sunrise_core::{geometry::Vec3, random::RandomSource};
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;
use sunrise_gameplay_common::game::commands_common::{CommandsCommonGameExt2 as _, Target};

/// A delay for each sensor from the mob's own random when the data has a `Brain`, none without.
#[test]
#[ignore = "daily"]
fn data_makes_a_brain_again_only_with_a_saved_one() {
    sunrise_gameplay_common::game::in_own_process(
        concat!(
            module_path!(),
            "::data_makes_a_brain_again_only_with_a_saved_one"
        )
        .split_once("::")
        .unwrap()
        .1,
        || {
            let mut resources = None;
            let mut fixture = crate::game::game_tests::tests::server_game(&mut resources);
            let game = fixture.game_mut();
            game.with_turn(|game, lp| {
                game.hold_console_body(
                    lp,
                    Box::new(sunrise_sim::motion::PlayerMotion::new(
                        game.motion,
                        Vec3::new(4.5, 200.0, 4.5),
                    )),
                );
                game.build_registries();
                game.set_allow_commands(true);
                assert!(game.run_command(lp, "forceload add 0 0"));
                for (n, kind, age, sensors) in [
                    (1, "camel", 0, 4),
                    (2, "happy_ghast", 0, 5),
                    (3, "happy_ghast", -24000, 5),
                ] {
                    let uuid = format!("0000d09d-0000-0000-0000-00000000000{n}");
                    let data = format!("UUID:[I;53405,0,0,{n}],Age:{age},NoAI:1b,NoGravity:1b");
                    let summon = format!("summon {kind} 4.5 200 4.5 {{{data}}}");
                    assert!(game.run_command(lp, &summon));
                    let random =
                        |game: &crate::game::ServerGame<'_>,
                         lp: &crate::game::server_side::ServerTurn| {
                            let uuid = sunrise_sim::save::uuid_from_text(&uuid).unwrap();
                            let Some(Target::Mob(id)) = game.target_with_uuid(lp, uuid) else {
                                panic!("no {kind}");
                            };
                            let key = lp
                                .common
                                .lv
                                .store
                                .by_id(mod_api::EntityId::new(id).unwrap())
                                .and_then(|entry| entry.entity_key())
                                .unwrap();
                            lp.common.lv.bodies.mobs.get(key).unwrap().random.clone()
                        };
                    for (command, draws) in [
                        (format!("data merge entity {uuid} {{Health:5f}}"), sensors),
                        (
                            format!("data modify entity {uuid} Health set value 6f"),
                            sensors,
                        ),
                        (format!("data remove entity {uuid} Brain"), 0),
                    ] {
                        let mut want = random(game, lp);
                        assert!(game.run_command(lp, &command), "{command}");
                        for _ in 0..draws {
                            want.next_int_bound(20).unwrap();
                        }
                        assert_eq!(
                            random(game, lp).next_float(),
                            want.next_float(),
                            "{kind} {age}: {command}"
                        );
                    }
                }
            });
        },
    );
}
