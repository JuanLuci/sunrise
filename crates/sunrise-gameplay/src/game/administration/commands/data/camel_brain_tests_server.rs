//! `/data` on a camel makes its brain again, and on a mob without one makes nothing.
use sunrise_core::{geometry::Vec3, random::RandomSource};
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;
use sunrise_gameplay_common::game::commands_common::{CommandsCommonGameExt2 as _, Target};
use sunrise_sim::random_source;

/// Two gate seeds, and four sensor delays from the camel's own random, when the data has a `Brain`;
/// nothing without, nor for a horse, which has no brain.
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
                let types = game.common.res.mob_types();
                let mut ids: Vec<_> = types.keys().cloned().collect();
                ids.sort();
                let mut bad = Vec::new();
                for id in &ids {
                    for brain in ["", ",Brain:{memories:{}}"] {
                        let snbt = format!("{{id:\"{id}\",Pos:[4.5d,200d,4.5d],UUID:[I;1,2,3,4]{brain}}}");
                        let tag = sunrise_core::nbt::parse_snbt(&snbt).unwrap().0;
                        let load = || sunrise_sim::entity_nbt::mob_from_nbt_into(&tag, types, 77, None, &Default::default(), None).map(|(_, m, _)| m.random.clone().next_long());
                        let (first, taken) = random_source::record_seeds(load);
                        let second = random_source::discard_seeds(load);
                        // `complete` on a tape nobody replayed: it is empty.
                        if !taken.complete() || first != second {
                            bad.push(format!("{id}{brain} seeds:{} same:{}", !taken.complete(), first == second));
                        }
                    }
                }
                panic!("SONDA {} kinds, take seeds or differ: {bad:?}", ids.len());
                #[allow(unreachable_code)]
                for (n, kind, lists, sensors) in [(1, "camel", 2, 4), (2, "horse", 0, 0)] {
                    let uuid = format!("0000d09d-0000-0000-0000-00000000000{n}");
                    let data = format!("UUID:[I;53405,0,0,{n}],NoAI:1b,NoGravity:1b");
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
                    for (change, brain) in [
                        (format!("merge entity {uuid} {{Health:5f}}"), true),
                        (format!("modify entity {uuid} Health set value 6f"), true),
                        (format!("remove entity {uuid} Brain"), false),
                    ] {
                        if kind == "horse" && !brain {
                            continue;
                        }
                        let name = format!("{kind}: {change}");
                        let (seeds, draws) = if brain { (lists, sensors) } else { (0, 0) };
                        let mut want = random(game, lp);
                        let (ran, taken) = random_source::record_seeds(|| {
                            game.run_command(lp, &format!("data {change}"))
                        });
                        assert!(ran, "{name}");
                        random_source::replay_seeds(taken.clone(), || {
                            for _ in 0..seeds {
                                random_source::unique_seed();
                            }
                        });
                        assert!(taken.complete(), "{name}: not {seeds} seeds");
                        for _ in 0..draws {
                            want.next_int_bound(20).unwrap();
                        }
                        assert_eq!(random(game, lp).next_float(), want.next_float(), "{name}");
                    }
                }
            });
        },
    );
}
