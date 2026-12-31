//! `/data` on a camel or a happy ghast makes its brain again, and on a mob without one makes nothing.
//! A ghastling it makes grown is set up as a grown one.
use sunrise_core::{geometry::Vec3, random::RandomSource};
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;
use sunrise_gameplay_common::game::commands_common::{CommandsCommonGameExt2 as _, Target};
use sunrise_sim::{mobs::mod_behaviors::BehaviorTarget, random_source};

/// A seed for each shuffled list, and a delay for each sensor from the mob's own random, when the
/// data has a `Brain`; nothing without, nor for a horse, which has no brain.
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
                for (n, kind, age, lists, sensors) in [
                    (1, "camel", 0, 2, 4),
                    (2, "horse", 0, 0, 0),
                    (3, "happy_ghast", 0, 1, 5),
                    (4, "happy_ghast", -24000, 1, 5),
                ] {
                    let uuid = format!("0000d09d-0000-0000-0000-00000000000{n}");
                    let data = format!("UUID:[I;53405,0,0,{n}],Age:{age},NoAI:1b,NoGravity:1b");
                    let summon = format!("summon {kind} 4.5 200 4.5 {{{data}}}");
                    assert!(game.run_command(lp, &summon));
                    let find =
                        |game: &crate::game::ServerGame<'_>,
                         lp: &crate::game::server_side::ServerTurn| {
                            let uuid = sunrise_sim::save::uuid_from_text(&uuid).unwrap();
                            let Some(Target::Mob(id)) = game.target_with_uuid(lp, uuid) else {
                                panic!("no {kind}");
                            };
                            lp.common
                                .lv
                                .store
                                .by_id(mod_api::EntityId::new(id).unwrap())
                                .and_then(|entry| entry.entity_key())
                                .unwrap()
                        };
                    // What mods still have to add to the brain that stays.
                    let pending = Some(BehaviorTarget::Animal(1));
                    for (change, brain) in [
                        (format!("merge entity {uuid} {{Health:5f}}"), true),
                        (format!("modify entity {uuid} Health set value 6f"), true),
                        (format!("remove entity {uuid} Brain"), false),
                    ] {
                        if kind == "horse" && !brain {
                            continue;
                        }
                        let name = format!("{kind} {age}: {change}");
                        let (seeds, draws) = if brain { (lists, sensors) } else { (0, 0) };
                        let key = find(game, lp);
                        let mob = lp.common.lv.bodies.mobs.get_mut(key).unwrap();
                        let mut want = mob.random.clone();
                        mob.staged_parts.pending_behaviors = pending;
                        let generation = mob.staged_parts.brain_generation;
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
                        let key = find(game, lp);
                        let mob = lp.common.lv.bodies.mobs.get(key).unwrap();
                        assert_eq!(mob.random.clone().next_float(), want.next_float(), "{name}");
                        if kind != "horse" {
                            let staged = &mob.staged_parts;
                            assert_eq!(staged.pending_behaviors, pending, "{name}");
                            let made = generation + u64::from(brain);
                            assert_eq!(staged.brain_generation, made, "{name}");
                        }
                    }
                    if kind == "happy_ghast" {
                        let cooldown = "\"minecraft:temptation_cooldown_ticks\"";
                        let memory = format!("{{memories:{{{cooldown}:{{value:100}}}}}}");
                        assert!(game.run_command(
                            lp,
                            &format!("data merge entity {uuid} {{Age:0,Health:7f,Brain:{memory}}}")
                        ));
                        let kept = game.run_command(
                            lp,
                            &format!("data get entity {uuid} Brain.memories.{cooldown}"),
                        );
                        assert_eq!(kept, age == 0, "a ghastling that grows forgets");
                        let key = find(game, lp);
                        let ghast = lp.common.lv.bodies.mobs.get(key).unwrap();
                        assert!(
                            ghast.ai.goals.has("RandomFloatAroundGoal"),
                            "{age}: a grown one flies by its goals"
                        );
                    }
                }
            });
        },
    );
}
