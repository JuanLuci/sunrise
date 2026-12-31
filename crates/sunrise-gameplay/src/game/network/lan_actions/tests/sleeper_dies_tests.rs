//! Whatever gets a sleeper up leaves them beside the bed and the bed free at once.
use crate::game::ServerGame;
use crate::game::native_guest_turn_tests::with_resident_guests;
use crate::game::server_side::ServerTurn;
use sunrise_core::geometry::Vec3;
use sunrise_gameplay_common::game::commands_common::CommandsCommonGameExt2 as _;
use sunrise_gameplay_common::game::native_entity_refs_common::NativeEntityRefsCommonGameExt1 as _;
use sunrise_items::items::ItemStack;

const HEAD: [i32; 3] = [5, 64, 5];

/// Guest 12 lies in a bed on a stone floor, hurt by nothing yet.
fn with_sleeper(test: impl FnOnce(&mut ServerGame<'_>, &mut ServerTurn)) {
    with_resident_guests(|game| {
        game.with_turn(|game, lp| {
            let registry = &game.pack.assets.registry;
            let stone = registry.default_state("minecraft:stone").unwrap();
            let bed = registry.default_state("minecraft:red_bed").unwrap();
            for (x, z) in (0..12).flat_map(|x| (0..12).map(move |z| (x, z))) {
                lp.common.lv.world.set(x, 63, z, stone).unwrap();
            }
            for (part, z) in [("head", 5), ("foot", 6)] {
                let props = [("facing", "north"), ("part", part), ("occupied", "true")];
                let state = game.common.with_props(bed, &props).unwrap();
                lp.common.lv.world.set(5, 64, z, state).unwrap();
            }
            game.server.player_beds.push((lp.common.lv.dim(), HEAD));
            let host = game.server.lan.as_mut().unwrap();
            // Nothing hurts a player whose client has not loaded yet.
            host.hub.update_guest(12, |g| g.load_timeout = 0).unwrap();
            game.as_player(lp, 12, |_, lp| {
                lp.common.pl.sleeping = Some(HEAD);
                let player = lp.common.pl.player.as_mut().unwrap();
                player.position = Vec3::new(5.5, 64.6875, 5.5);
                player.set_sleeping(true).unwrap();
            })
            .unwrap();
            test(game, lp);
        });
    });
}

/// The bed is free, without waiting for the level's tick to look for left beds.
fn bed_is_free(game: &ServerGame<'_>, lp: &ServerTurn) -> bool {
    let head = lp.common.lv.world.block(HEAD[0], HEAD[1], HEAD[2]);
    game.common.with_props(head, &[("occupied", "false")]) == Some(head)
}

#[test]
#[ignore = "daily"]
fn a_sleeper_who_burns_to_death_leaves_everything_beside_the_bed() {
    with_sleeper(|game, lp| {
        let key = game.server.lan.as_ref().unwrap().hub.guests[0].player;
        game.as_player(lp, 12, |_, lp| {
            lp.common.pl.inventory[0] = Some(ItemStack::new("minecraft:diamond", 3));
            let player = lp.common.pl.player.as_mut().unwrap();
            player.set_health(1.0, false).unwrap();
            player.fire_ticks = 20;
        })
        .unwrap();

        game.guest_server_tick(lp, 12, true);

        let record = game.server.players.get(key).unwrap();
        assert!(!record.mode_view().is_sleeping());
        let (level, at) = record.server.data.last_death.clone().expect("a death");
        assert_eq!(level, lp.common.lv.dim().id());
        assert_eq!(at[1], 64);
        assert_ne!([at[0], at[2]], [5, 5]);
        let (item, _) = lp.common.lv.bodies.items.iter().next().expect("a drop");
        let fell = lp.common.lv.store.base(item).unwrap().position();
        assert_eq!(
            [fell.x.floor() as i32, fell.z.floor() as i32],
            [at[0], at[2]]
        );
        assert!(bed_is_free(game, lp));
    });
}

#[test]
#[ignore = "daily"]
fn a_sleeper_killed_by_a_command_dies_beside_the_bed_at_once() {
    with_sleeper(|game, lp| {
        let key = game.server.lan.as_ref().unwrap().hub.guests[0].player;
        game.as_player(lp, 12, |_, lp| {
            lp.common.pl.inventory[0] = Some(ItemStack::new("minecraft:diamond", 3));
        })
        .unwrap();

        assert!(game.kill_target(lp, crate::game::commands::Target::Guest(12)));

        let record = game.server.players.get(key).unwrap();
        assert!(!record.mode_view().is_sleeping());
        let (_, at) = record.server.data.last_death.clone().expect("a death");
        assert_ne!([at[0], at[2]], [5, 5]);
        assert_eq!(lp.common.lv.bodies.items.iter().count(), 1);
        assert!(bed_is_free(game, lp));
    });
}

#[test]
#[ignore = "daily"]
fn a_sleeper_a_mod_wakes_leaves_the_bed_free_at_once() {
    for in_their_turn in [false, true] {
        with_sleeper(|game, lp| {
            let entity = game.entity(lp, 12).unwrap();
            let living = game.living(lp, entity).unwrap();
            let wake = |game: &mut ServerGame<'_>, lp: &mut ServerTurn| {
                assert!(game.living_stop_sleeping(lp, living));
                assert!(bed_is_free(game, lp));
                assert!(!game.living_stop_sleeping(lp, living));
            };
            if in_their_turn {
                game.as_player(lp, 12, wake).unwrap();
            } else {
                wake(game, lp);
            }
            assert!(game.server.player_beds.is_empty());
        });
    }
}

/// Whether they leave by themselves, the night is over or their bed is gone, in their own tick or from outside it.
#[test]
#[ignore = "daily"]
fn a_sleeper_who_gets_up_stands_beside_a_free_bed_at_once() {
    type Up = fn(&mut ServerGame<'_>, &mut ServerTurn, usize);
    let ways: [(&str, Up, i32); 3] = [
        ("leaves", |g, lp, gi| g.wake_guest(lp, gi, false, true), 100),
        ("morning", |g, lp, _| g.wake_guests(lp), 100),
        (
            "no bed",
            |g, lp, gi| {
                let air = (g.pack.assets.registry.default_state("minecraft:air")).unwrap();
                lp.common.lv.world.set(5, 64, 5, air).unwrap();
                g.guest_sleep_tick(lp, gi, true);
            },
            0,
        ),
    ];
    for (name, up, timer) in ways {
        with_sleeper(|game, lp| {
            let level = lp.common.lv.dim().id().to_owned();
            let hub = &mut game.server.lan.as_mut().unwrap().hub;
            hub.guests.update_all(|g| g.dimension = level.clone());
            let gi = game.guest_index(12).unwrap();
            let teleports = |game: &ServerGame<'_>| {
                let hub = &game.server.lan.as_ref().unwrap().hub;
                hub.guests[gi].teleport_counter
            };
            let before = teleports(game);
            up(game, lp, gi);
            assert_eq!(teleports(game), before + 1, "{name}");
            assert!(game.server.player_beds.is_empty(), "{name}");
            assert!(name == "no bed" || bed_is_free(game, lp), "{name}");
            let now = game.as_player(lp, 12, |_, lp| {
                let at = lp.common.pl.player.as_ref().unwrap().position;
                (lp.common.pl.sleeping, lp.common.pl.sleep_timer, at.y)
            });
            let y = if name == "no bed" { 64.6875 } else { 64.0 };
            assert_eq!(now, Some((None, timer, y)), "{name}");
        });
    }
}

#[test]
#[ignore = "daily"]
fn a_sleeping_spectator_who_goes_to_a_player_gets_up() {
    with_sleeper(|game, lp| {
        game.as_player(lp, 13, |_, lp| {
            let player = lp.common.pl.player.as_mut().unwrap();
            player.position = Vec3::new(9.5, 64.0, 2.5);
        })
        .unwrap();
        let gi = game.guest_index(12).unwrap();
        game.guest_spectate_teleport(lp, gi, 13);
        assert!(bed_is_free(game, lp));
        game.as_player(lp, 12, |_, lp| {
            assert_eq!(lp.common.pl.sleeping, None);
            let at = lp.common.pl.player.as_ref().unwrap().position;
            assert_eq!(at, Vec3::new(9.5, 64.0, 2.5));
        })
        .unwrap();
    });
}

#[test]
#[ignore = "daily"]
fn a_sleeper_put_in_spectator_mode_gets_up_in_their_next_tick() {
    use sunrise_core::game_mode::GameMode;
    with_sleeper(|game, lp| {
        game.common.set_day_time(&lp.common.lv, 13_000);
        for (mode, sleeping) in [
            (GameMode::Survival, Some(HEAD)),
            (GameMode::Spectator, None),
        ] {
            game.as_player(lp, 12, |game, lp| {
                game.set_game_mode(lp, mode);
            })
            .unwrap();
            let gi = game.guest_index(12).unwrap();
            game.guest_sleep_tick(lp, gi, true);
            let now = game.as_player(lp, 12, |_, lp| lp.common.pl.sleeping);
            assert_eq!(now, Some(sleeping), "{mode:?}");
        }
    });
}

/// By day the bed's own rule gets them up first, and that one leaves the sleep counter at 100.
#[test]
#[ignore = "daily"]
fn the_bed_rule_gets_a_sleeping_spectator_up_before_their_mode_does() {
    for (time, counter) in [(13_000, 0), (6_000, 100)] {
        with_sleeper(|game, lp| {
            game.common.set_day_time(&lp.common.lv, time);
            game.as_player(lp, 12, |game, lp| {
                game.set_game_mode(lp, sunrise_core::game_mode::GameMode::Spectator);
            })
            .unwrap();
            let gi = game.guest_index(12).unwrap();
            game.guest_sleep_tick(lp, gi, true);
            let now = game.as_player(lp, 12, |_, lp| {
                (lp.common.pl.sleeping, lp.common.pl.sleep_timer)
            });
            assert_eq!(now, Some((None, counter)), "{time}");
        });
    }
}

/// The keys of the death messages sent while `act` runs.
fn death_messages(
    game: &mut ServerGame<'_>,
    lp: &mut ServerTurn,
    act: impl FnOnce(&mut ServerGame<'_>, &mut ServerTurn),
) -> Vec<String> {
    game.server.chat_capture = Some(Vec::new());
    game.server.cmds.0.capture_public_chat = true;
    act(game, lp);
    game.server.cmds.0.capture_public_chat = false;
    let said = game.server.chat_capture.take().unwrap();
    let keys = said.iter().filter_map(|text| text.translation_key());
    let deaths = keys.filter(|key| key.starts_with("death."));
    deaths.map(str::to_owned).collect()
}

#[test]
#[ignore = "daily"]
fn a_player_killed_by_a_command_is_told_who_they_were_fighting() {
    use crate::game::commands::Target;
    let (alone, fighting) = (
        "death.attack.genericKill",
        "death.attack.genericKill.player",
    );
    for (attacker, ticks_ago, asleep, told) in [
        (None, 0, true, alone),
        (None, 0, false, alone),
        (Some("zombie"), 15, false, fighting),
        (Some("zombie"), 15, true, fighting),
        (Some("player"), 15, false, fighting),
        (Some("zombie"), 101, false, alone),
    ] {
        with_sleeper(|game, lp| {
            let by = attacker.map(|kind| {
                if kind == "player" {
                    return Target::Guest(13);
                }
                let summon = "summon zombie 9.5 64 2.5 {NoAI:1b,UUID:[I;1,2,3,4]}";
                assert!(game.as_console(lp, |game, lp| game.run_command(lp, summon)));
                let uuid = sunrise_sim::lan::playerdata::ints_uuid([1, 2, 3, 4]);
                game.target_by_uuid(lp, uuid).unwrap()
            });
            if by.is_some() || !asleep {
                let gi = game.guest_index(12).unwrap();
                game.wake_guest(lp, gi, false, true);
            }
            if by.is_some() {
                let kind = "minecraft:mob_attack";
                assert!(game.hurt_target(lp, Target::Guest(12), 1.0, kind, by, by, None));
            }
            game.level_data.game_time += ticks_ago;
            if by.is_some() && asleep {
                game.as_player(lp, 12, |_, lp| lp.common.pl.sleeping = Some(HEAD))
                    .unwrap();
            }
            let messages = death_messages(game, lp, |game, lp| {
                assert!(game.kill_target(lp, Target::Guest(12)));
            });
            assert_eq!(messages, [told], "{attacker:?} {ticks_ago} {asleep}");
        });
    }
}

/// A mod makes `/kill` a scratch: the death that comes later is told as what it is.
#[test]
#[ignore = "daily"]
fn a_survived_kill_command_does_not_name_the_next_death() {
    use crate::game::commands::Target;
    struct Scratch;
    #[mod_api::__subscriptions]
    impl mod_api::Hooks for Scratch {
        fn living_damage_pre(
            &self,
            _: &mut dyn mod_api::HitHost,
            event: &mut mod_api::LivingDamagePreEvent<'_>,
        ) {
            if event.source.damage_type == "minecraft:generic_kill" {
                event.container.set_new_damage(1.0).unwrap();
            }
        }
    }
    sunrise_gameplay_common::game::in_own_process(
        "game::server_side::lan_actions_server::guest_body::sleeper_dies_tests::a_survived_kill_command_does_not_name_the_next_death",
        || {
            let mods = vec![mod_api::ModEntry::new("scratch", Box::new(Scratch))];
            mod_platform::testing::with_mods(mods.into(), || {
                with_sleeper(|game, lp| {
                    let messages = death_messages(game, lp, |game, lp| {
                        game.kill_target(lp, Target::Guest(12));
                    });
                    assert!(messages.is_empty(), "{messages:?}");
                    let health = game.as_player(lp, 12, |_, lp| {
                        let player = lp.common.pl.player.as_mut().unwrap();
                        player.health.invulnerable_time = 0;
                        player.health.health()
                    });
                    assert_eq!(health, Some(19.0));
                    let messages = death_messages(game, lp, |game, lp| {
                        let kind = "minecraft:generic";
                        assert!(game.hurt_target(
                            lp,
                            Target::Guest(12),
                            100.0,
                            kind,
                            None,
                            None,
                            None
                        ));
                    });
                    assert_eq!(messages, ["death.attack.generic"]);
                });
            });
        },
    );
}
