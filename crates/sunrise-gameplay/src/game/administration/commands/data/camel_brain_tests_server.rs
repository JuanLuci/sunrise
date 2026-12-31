//! `/data` on a camel makes its brain again.
use sunrise_core::{geometry::Vec3, random::RandomSource};
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;
use sunrise_gameplay_common::game::commands_common::{CommandsCommonGameExt2 as _, Target};
use sunrise_sim::random_source;

const UUID: &str = "0000d09d-0000-0000-0000-000000000001";

/// Two gate seeds, and four sensor delays from the camel's own random, when the data has a `Brain`;
/// nothing without.
#[test]
#[ignore = "daily"]
fn data_makes_a_camels_brain_again_only_with_a_saved_one() {
    sunrise_gameplay_common::game::in_own_process(
        concat!(
            module_path!(),
            "::data_makes_a_camels_brain_again_only_with_a_saved_one"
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
                assert!(game.run_command(
                    lp,
                    "summon camel 4.5 200 4.5 {UUID:[I;53405,0,0,1],NoAI:1b,NoGravity:1b}"
                ));
                let random =
                    |game: &crate::game::ServerGame<'_>,
                     lp: &crate::game::server_side::ServerTurn| {
                        let uuid = sunrise_sim::save::uuid_from_text(UUID).unwrap();
                        let Some(Target::Mob(id)) = game.target_with_uuid(lp, uuid) else {
                            panic!("no camel");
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
                for (command, seeds, draws) in [
                    (format!("data merge entity {UUID} {{Health:5f}}"), 2, 4),
                    (
                        format!("data modify entity {UUID} Health set value 6f"),
                        2,
                        4,
                    ),
                    (format!("data remove entity {UUID} Brain"), 0, 0),
                ] {
                    let mut want = random(game, lp);
                    let (ran, taken) =
                        random_source::record_seeds(|| game.run_command(lp, &command));
                    assert!(ran, "{command}");
                    random_source::replay_seeds(taken.clone(), || {
                        for _ in 0..seeds {
                            random_source::unique_seed();
                        }
                    });
                    assert!(taken.complete(), "{command}: not {seeds} seeds");
                    for _ in 0..draws {
                        want.next_int_bound(20).unwrap();
                    }
                    assert_eq!(
                        random(game, lp).next_float(),
                        want.next_float(),
                        "{command}"
                    );
                }
            });
        },
    );
}
