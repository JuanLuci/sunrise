//! A container that refuses to open has closed the window that was open.
use std::sync::Arc;
use sunrise_core::nbt::{Tag, parse_snbt};
use sunrise_gameplay_common::game::lan_actions::MenuOpen;
use sunrise_level::{chunk::Chunk, containers::BlockEntity};
use sunrise_sim::lan::PlayerBodies as _;

#[test]
#[ignore = "daily"]
fn a_locked_container_closes_the_window_that_was_open() {
    sunrise_gameplay_common::game::in_own_process(
        concat!(
            module_path!(),
            "::a_locked_container_closes_the_window_that_was_open"
        )
        .split_once("::")
        .unwrap()
        .1,
        || {
            super::super::native_guest_turn_tests::with_guests(|game| {
                game.with_turn(|game, lp| {
                    game.options.dedicated = Some(Vec::new());
                    let world = &mut lp.common.lv.world;
                    world.chunks.insert((0, 0), Arc::new(Chunk::empty(0, 0)));
                    let key = game.server.lan.as_ref().unwrap().hub.guests[0].player;
                    let at = game.server.players.body_view(key).unwrap().body.position();
                    let at = at.map(|v| v as i32);
                    let registry = &game.pack.assets.registry;
                    let barrel = registry.default_state("minecraft:barrel").unwrap();
                    let [open, locked] = [2, 3].map(|z| (at[0], at[1], at[2] + z));
                    for pos in [open, locked] {
                        world.set(pos.0, pos.1, pos.2, barrel).unwrap();
                        let items = BlockEntity::Chest(vec![None; 27].into());
                        world.block_entities.insert(pos, items);
                    }
                    let lock: Tag = parse_snbt("{lock:{items:\"minecraft:stick\"}}").unwrap().0;
                    world.set_block_lock(locked, &lock);

                    let window = |game: &crate::game::ServerGame<'_>| {
                        let guest = &game.server.lan.as_ref().unwrap().hub.guests[0];
                        guest.menu.as_ref().map(|menu| menu.window)
                    };
                    assert_eq!(game.lan_open_container(lp, 12, open), MenuOpen::Opened);
                    assert!(window(game).is_some());
                    assert_eq!(game.lan_open_container(lp, 12, locked), MenuOpen::Refused);
                    assert_eq!(window(game), None);
                })
            });
        },
    );
}
