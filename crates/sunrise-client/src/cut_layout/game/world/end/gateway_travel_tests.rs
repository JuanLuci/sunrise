//! `EndGatewayBlock.entityInside` and `Entity.handlePortal` over whole level
//! ticks: every entity that may use a portal leaves through an End gateway, in
//! the End and in any other level where the gateway has an exit.

use std::sync::Arc;
use sunrise_core::geometry::Vec3;
use sunrise_gameplay::game::ServerGame;
use sunrise_gameplay::game::native_entity_refs::tests::with_game;
use sunrise_gameplay::game::server_side::ServerTurn;
use sunrise_gameplay_common::game::Dim;
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;
use sunrise_level::chunk::Chunk;
use sunrise_sim::store::base::{BaseFlags, EntityBase};
use sunrise_sim::store::occupant::ServerOccupant;

/// Every kind here has its own gateway: one stays shut for 40 ticks after each entity.
const TRAVELLERS: [(&str, &str); 13] = [
    (
        "item",
        r#"Item:{id:"minecraft:coal",count:9},PickupDelay:0s"#,
    ),
    ("experience_orb", "Value:5s"),
    ("pig", "NoAI:1b"),
    ("oak_boat", ""),
    ("minecart", ""),
    ("arrow", ""),
    ("trident", ""),
    ("ender_pearl", ""),
    ("snowball", ""),
    ("fireball", ""),
    ("wind_charge", ""),
    ("tnt", "fuse:80s"),
    (
        "falling_block",
        r#"BlockState:{Name:"minecraft:sand"},Time:1"#,
    ),
];

fn in_level(dim: Dim, test: impl FnOnce(&mut ServerGame<'_>, &mut ServerTurn)) {
    with_game(|game| {
        game.with_turn(|game, lp| {
            game.build_registries();
            game.set_allow_commands(true);
            if dim != Dim::Overworld {
                game.adopt_level_dim(lp, dim).unwrap();
            }
            for z in [0, -1] {
                lp.common
                    .lv
                    .world
                    .chunks
                    .insert((0, z), Arc::new(Chunk::empty(0, z)));
                lp.common.load_ticking_neighbourhood(0, z);
                lp.lv.streaming.forced.insert((0, z));
            }
            test(game, lp);
        });
    });
}

fn run(game: &mut ServerGame<'_>, lp: &mut ServerTurn, command: &str) {
    assert!(game.run_command(lp, command), "{command}");
}

/// A gateway at 4 `y` 0 that leads exactly to 4 `exit` -10.
fn gateway(game: &mut ServerGame<'_>, lp: &mut ServerTurn, y: i32, exit: i32) {
    run(
        game,
        lp,
        &format!(
            "setblock 4 {y} 0 minecraft:end_gateway{{Age:300L,ExactTeleport:1b,exit_portal:[I;4,{exit},-10]}}"
        ),
    );
}

/// Summons a weightless `kind` at 4.5 `y` 0.5 under the UUID [`entity`] finds.
fn summon(
    game: &mut ServerGame<'_>,
    lp: &mut ServerTurn,
    uuid: i32,
    kind: &str,
    y: f64,
    fields: &str,
) {
    let comma = if fields.is_empty() { "" } else { "," };
    run(
        game,
        lp,
        &format!(
            "summon minecraft:{kind} 4.5 {y} 0.5 {{UUID:[I;0,0,0,{uuid}],NoGravity:1b{comma}{fields}}}"
        ),
    );
}

fn entity(lp: &ServerTurn, uuid: i32) -> &EntityBase {
    let store = &lp.common.lv.store;
    let uuid = sunrise_sim::lan::playerdata::ints_uuid([0, 0, 0, uuid]);
    let key = store
        .by_uuid(uuid)
        .and_then(|occupant| occupant.entity_key());
    store.base(key.expect("the entity is live")).unwrap()
}

fn tick(game: &mut ServerGame<'_>, lp: &mut ServerTurn, ticks: usize) {
    for _ in 0..ticks {
        game.tick_world(lp, true).unwrap();
    }
}

fn every_kind_leaves_through_a_gateway(dim: Dim) {
    in_level(dim, |game, lp| {
        let ys = || (0..TRAVELLERS.len() as i32).map(|i| (i + 1, 100 + 10 * i));
        for ((uuid, y), (kind, fields)) in ys().zip(TRAVELLERS) {
            gateway(game, lp, y, y - 50);
            summon(game, lp, uuid, kind, f64::from(y) + 0.2, fields);
        }
        tick(game, lp, 2);
        let stuck: Vec<_> = ys()
            .zip(TRAVELLERS)
            .filter_map(|((uuid, y), (kind, _))| {
                let at = entity(lp, uuid).position();
                (at != Vec3::new(4.5, f64::from(y - 50), -9.5)).then_some((kind, y, at))
            })
            .collect();
        assert!(stuck.is_empty(), "not at the exit: {stuck:#?}");
    });
}

#[test]
#[ignore = "daily"]
fn every_kind_leaves_through_a_gateway_in_the_end() {
    every_kind_leaves_through_a_gateway(Dim::End);
}

#[test]
#[ignore = "daily"]
fn every_kind_leaves_through_a_gateway_in_the_overworld() {
    every_kind_leaves_through_a_gateway(Dim::Overworld);
}

#[test]
#[ignore = "daily"]
fn an_item_in_a_gateway_reaches_the_exit_two_ticks_later() {
    in_level(Dim::End, |game, lp| {
        gateway(game, lp, 200, 150);
        let coal = r#"Item:{id:"minecraft:coal",count:9},PickupDelay:0s"#;
        summon(game, lp, 1, "item", 200.2, coal);
        tick(game, lp, 1);
        assert_eq!(entity(lp, 1).position(), Vec3::new(4.5, 200.2, 0.5));
        tick(game, lp, 1);
        assert_eq!(entity(lp, 1).position(), Vec3::new(4.5, 150.0, -9.5));
        let id = entity(lp, 1).id.get();
        assert_eq!(lp.lv.portal_states.entities[&id].cooldown, 300);
    });
}

#[test]
#[ignore = "daily"]
fn a_traveller_keeps_its_motion_and_rotation_and_a_pearl_loses_both() {
    in_level(Dim::End, |game, lp| {
        for (uuid, y, kind) in [(1, 200, "pig"), (2, 220, "ender_pearl")] {
            gateway(game, lp, y, y - 50);
            let moving = "Motion:[0.05d,0.0d,0.0d],Rotation:[30f,10f]";
            summon(game, lp, uuid, kind, f64::from(y) + 0.2, moving);
        }
        tick(game, lp, 2);
        let (pig, pearl) = (entity(lp, 1), entity(lp, 2));
        assert!(pig.position().x > 4.5 && pig.position().z == -9.5);
        assert!(pig.velocity.x > 0.0);
        assert!(!pig.flags.contains(BaseFlags::ON_GROUND));
        assert_eq!(pearl.position(), Vec3::new(4.5, 170.0, -9.5));
        assert_eq!(pearl.velocity, Vec3::ZERO);
    });
}

#[test]
#[ignore = "daily"]
fn a_vehicle_takes_its_passenger_through_a_gateway() {
    in_level(Dim::End, |game, lp| {
        gateway(game, lp, 200, 150);
        let pig = r#"Passengers:[{id:"minecraft:pig",UUID:[I;0,0,0,2],NoAI:1b}]"#;
        summon(game, lp, 1, "minecart", 200.2, pig);
        tick(game, lp, 3);
        let (cart, pig) = (entity(lp, 1), entity(lp, 2));
        assert_eq!(cart.position(), Vec3::new(4.5, 150.0, -9.5));
        assert!((pig.position().y - 150.0).abs() < 1.0 && pig.position().z == -9.5);
        assert_eq!(
            lp.common
                .lv
                .store
                .riding()
                .vehicle_of(ServerOccupant::Entity(pig.key())),
            Some(ServerOccupant::Entity(cart.key()))
        );
    });
}

#[test]
#[ignore = "daily"]
fn entities_that_may_not_use_a_portal_stay_in_a_gateway() {
    in_level(Dim::End, |game, lp| {
        for y in [100, 120, 140, 160] {
            gateway(game, lp, y, y - 50);
        }
        summon(game, lp, 1, "wither", 100.2, "NoAI:1b");
        let coal = r#"Item:{id:"minecraft:coal",count:9},PortalCooldown:100"#;
        summon(game, lp, 2, "item", 120.2, coal);
        // The cart stops under the gateway; only its rider reaches into it.
        let pig = r#"Passengers:[{id:"minecraft:pig",UUID:[I;0,0,0,4],NoAI:1b}]"#;
        summon(game, lp, 3, "minecart", 139.2, pig);
        // A weightless stand is `noPhysics`, so no block affects it.
        summon(game, lp, 5, "armor_stand", 160.2, "");
        tick(game, lp, 5);
        for (uuid, y) in [(1, 100.2), (2, 120.2), (3, 139.2), (5, 160.2)] {
            assert_eq!(entity(lp, uuid).position(), Vec3::new(4.5, y, 0.5));
        }
        let pig = entity(lp, 4).position();
        assert!(pig.y < 140.0 && pig.y + 0.9 > 140.0 && pig.z == 0.5);
        // `setAsInsidePortal` restarts a cooldown that has not run out.
        let id = entity(lp, 2).id.get();
        assert!(lp.lv.portal_states.entities[&id].cooldown > 290);
    });
}

#[test]
#[ignore = "daily"]
fn an_entity_that_arrives_in_another_gateway_waits_out_its_cooldown_there() {
    in_level(Dim::End, |game, lp| {
        for (uuid, y, kind, fields) in [
            (1, 200, "item", r#"Item:{id:"minecraft:coal",count:9}"#),
            (2, 210, "ender_pearl", ""),
        ] {
            gateway(game, lp, y, y - 50);
            run(
                game,
                lp,
                &format!(
                    "setblock 4 {} -10 minecraft:end_gateway{{Age:300L,ExactTeleport:1b,exit_portal:[I;4,{},8]}}",
                    y - 50,
                    y - 100
                ),
            );
            summon(game, lp, uuid, kind, f64::from(y) + 0.2, fields);
        }
        tick(game, lp, 10);
        assert_eq!(entity(lp, 1).position(), Vec3::new(4.5, 150.0, -9.5));
        assert_eq!(entity(lp, 2).position(), Vec3::new(4.5, 160.0, -9.5));
        // The second gateway opens again after 40 ticks: the pearl's 2 ticks are over, the item's 300 are not.
        tick(game, lp, 50);
        assert_eq!(entity(lp, 1).position(), Vec3::new(4.5, 150.0, -9.5));
        assert_eq!(entity(lp, 2).position(), Vec3::new(4.5, 110.0, 8.5));
    });
}

#[test]
#[ignore = "daily"]
fn a_gateway_outside_the_end_without_an_exit_leads_nowhere() {
    in_level(Dim::Overworld, |game, lp| {
        run(game, lp, "setblock 4 200 0 minecraft:end_gateway{Age:300L}");
        summon(game, lp, 1, "ender_pearl", 200.2, "");
        tick(game, lp, 5);
        assert_eq!(entity(lp, 1).position(), Vec3::new(4.5, 200.2, 0.5));
    });
}

/// Pearls 1, 2 and 3 at rest at 4.5 `ys` 0.5. They joined in this order, but stand in the store
/// last to first: it moved its last row into the gap of each of the two older pearls that died.
fn pearls_out_of_store_order(game: &mut ServerGame<'_>, lp: &mut ServerTurn, ys: [f64; 3]) {
    for uuid in [8, 9] {
        summon(game, lp, uuid, "ender_pearl", 300.0, "Tags:[older]");
    }
    for (uuid, y) in (1..).zip(ys) {
        summon(game, lp, uuid, "ender_pearl", y, "Motion:[0d,0d,0d]");
    }
    run(game, lp, "kill @e[tag=older]");
    tick(game, lp, 1);
    let ids = [3, 2, 1].map(|uuid| entity(lp, uuid).id);
    let stored = lp.common.lv.store.iter_live_bases();
    assert!(stored.map(|(_, base)| base.id).eq(ids));
}

/// `EndGatewayBlock.entityInside` shuts the gateway behind the first entity the level ticks, so
/// the others follow in the order they joined.
#[test]
#[ignore = "daily"]
fn entities_in_one_gateway_leave_in_the_order_they_joined_the_level() {
    in_level(Dim::End, |game, lp| {
        pearls_out_of_store_order(game, lp, [200.2; 3]);
        gateway(game, lp, 200, 150);
        let mut left = Vec::new();
        for _ in 0..100 {
            tick(game, lp, 1);
            for uuid in 1..=3 {
                if entity(lp, uuid).position().z < 0.0 && !left.contains(&uuid) {
                    left.push(uuid);
                }
            }
        }
        assert_eq!(left, [1, 2, 3]);
    });
}

/// A projectile goes through a portal in its own tick: the order is the level's across portals too.
#[test]
#[ignore = "daily"]
fn projectiles_travel_in_the_order_they_joined_the_level() {
    in_level(Dim::End, |game, lp| {
        pearls_out_of_store_order(game, lp, [200.2, 220.2, 240.2]);
        for y in [200, 220, 240] {
            // The exit's chunk is not loaded, so the travellers wait for it in the order they left.
            run(
                game,
                lp,
                &format!(
                    "setblock 4 {y} 0 minecraft:end_gateway{{Age:300L,ExactTeleport:1b,exit_portal:[I;4000,100,4000]}}"
                ),
            );
        }
        tick(game, lp, 1);
        let waiting = &lp.lv.portal_states.gateway_arrivals;
        let travellers: Vec<_> = waiting.iter().map(|arrival| arrival.traveller).collect();
        assert_eq!(travellers, [1, 2, 3].map(|uuid| entity(lp, uuid).id.get()));
    });
}
