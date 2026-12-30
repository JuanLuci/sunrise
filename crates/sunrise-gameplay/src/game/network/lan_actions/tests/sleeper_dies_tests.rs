//! What a sleeper's own tick does to them happens beside the bed, not in it.
use crate::game::native_guest_turn_tests::with_resident_guests;
use sunrise_core::geometry::Vec3;
use sunrise_items::items::ItemStack;

const HEAD: [i32; 3] = [5, 64, 5];

#[test]
#[ignore = "daily"]
fn a_sleeper_who_burns_to_death_leaves_everything_beside_the_bed() {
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
            let dim = lp.common.lv.dim();
            game.server.player_beds.push((dim, HEAD));
            let host = game.server.lan.as_mut().unwrap();
            let key = host.hub.guests[0].player;
            // Nothing hurts a player whose client has not loaded yet.
            host.hub.update_guest(12, |g| g.load_timeout = 0).unwrap();
            game.as_player(lp, 12, |_, lp| {
                lp.common.pl.inventory[0] = Some(ItemStack::new("minecraft:diamond", 3));
                lp.common.pl.sleeping = Some(HEAD);
                let player = lp.common.pl.player.as_mut().unwrap();
                player.position = Vec3::new(5.5, 64.6875, 5.5);
                player.set_health(1.0, false).unwrap();
                player.set_sleeping(true).unwrap();
                player.fire_ticks = 20;
            })
            .unwrap();

            game.guest_server_tick(lp, 12, true);

            let record = game.server.players.get(key).unwrap();
            assert!(!record.mode_view().is_sleeping());
            let (level, at) = record.server.data.last_death.clone().expect("a death");
            assert_eq!(level, dim.id());
            assert_eq!(at[1], 64);
            assert_ne!([at[0], at[2]], [5, 5]);
            let (item, _) = lp.common.lv.bodies.items.iter().next().expect("a drop");
            let fell = lp.common.lv.store.base(item).unwrap().position();
            assert_eq!(
                [fell.x.floor() as i32, fell.z.floor() as i32],
                [at[0], at[2]]
            );
            let head = lp.common.lv.world.block(HEAD[0], HEAD[1], HEAD[2]);
            let free = [("occupied", "false")];
            assert_eq!(game.common.with_props(head, &free), Some(head));
        });
    });
}
