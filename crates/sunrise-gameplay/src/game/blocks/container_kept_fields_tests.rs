//! What a block entity takes from the item that places it and keeps beside its model.
use super::container_lock_tests::place;
use crate::game::game_tests::tests::server_game;
use sunrise_command::args::GameMode;
use sunrise_core::position::BlockPos;
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;

type Turn = crate::game::server_side::ServerTurn;

/// A creative player above a stone floor.
fn with_floor(name: &str, run: impl FnOnce(&mut crate::game::ServerGame<'_>, &mut Turn)) {
    let name =
        format!("game::server_side::block_items_server::container_kept_fields_tests::{name}");
    sunrise_gameplay_common::game::in_own_process(&name, || {
        let mut resources = None;
        let mut fixture = server_game(&mut resources);
        let game = fixture.game_mut();
        game.with_turn(|game, lp| {
            game.build_registries();
            game.set_allow_commands(true);
            game.set_mode(lp, GameMode::Creative);
            lp.common.lv.world.chunks.insert(
                (0, 0),
                std::sync::Arc::new(sunrise_level::chunk::Chunk::empty(0, 0)),
            );
            lp.common
                .lv
                .block_ticks
                .add_empty_chunk(BlockPos::new(0, 0, 0).chunk())
                .unwrap();
            assert!(game.run_command(lp, "forceload add 0 0"));
            assert!(game.run_command(lp, "fill 0 199 0 15 199 15 stone"));
            run(game, lp);
        });
    });
}

#[test]
#[ignore = "daily"]
fn a_container_keeps_the_components_it_was_placed_with() {
    with_floor(
        "a_container_keeps_the_components_it_was_placed_with",
        |game, lp| {
            let kept = |game: &crate::game::ServerGame<'_>, lp: &Turn, x: i32| {
                let data = game.block_entity_nbt(lp, [x, 200, 2]).unwrap();
                data.get("components")
                    .and_then(|c| c.get("minecraft:custom_data"))
                    .is_some()
            };
            for block in ["chest", "hopper", "beacon"] {
                place(
                    game,
                    lp,
                    &format!(
                        "{{id:\"minecraft:{block}\",count:1,components:{{\"minecraft:custom_data\":{{a:1}}}}}}"
                    ),
                );
                assert!(kept(game, lp, 2), "{block} placed");
                assert!(game.run_command(lp, "clone 2 200 2 2 200 2 4 200 2"));
                assert!(kept(game, lp, 4), "{block} cloned");
                place(game, lp, &format!("{{id:\"minecraft:{block}\",count:1}}"));
                assert!(!kept(game, lp, 2), "{block} placed without");
                assert!(game.run_command(lp, "clone 2 200 2 2 200 2 4 200 2"));
                assert!(!kept(game, lp, 4), "{block} cloned without");
                assert!(game.run_command(lp, "setblock 4 200 2 air"));
            }
        },
    );
}

#[test]
#[ignore = "daily"]
fn a_placed_hopper_keeps_the_cooldown_of_its_data() {
    with_floor(
        "a_placed_hopper_keeps_the_cooldown_of_its_data",
        |game, lp| {
            place(
                game,
                lp,
                "{id:\"minecraft:hopper\",count:1,components:{\"minecraft:block_entity_data\":{id:\"minecraft:hopper\",TransferCooldown:7}}}",
            );
            assert_eq!(game.hopper_cooldown(lp, (2, 200, 2)), 7);
            place(game, lp, "{id:\"minecraft:hopper\",count:1}");
            assert_eq!(game.hopper_cooldown(lp, (2, 200, 2)), -1);
        },
    );
}
