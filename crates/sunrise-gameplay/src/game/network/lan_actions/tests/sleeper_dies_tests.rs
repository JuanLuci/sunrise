//! Whatever gets a sleeper up leaves them beside the bed and the bed free at once.
use crate::game::ServerGame;
use crate::game::native_guest_turn_tests::with_resident_guests;
use crate::game::server_side::ServerTurn;
use sunrise_core::geometry::Vec3;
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
