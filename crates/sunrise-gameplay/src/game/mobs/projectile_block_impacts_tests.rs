use crate::game::native_entity_refs::tests::with_game;
use crate::game::native_guest_turn_tests::with_guests_for_role;
use std::sync::Arc;
use sunrise_command::args::GameMode;
use sunrise_core::geometry::Vec3;
use sunrise_core::nbt::Tag;
use sunrise_core::random::{EntityRandom, LegacyRandom};
use sunrise_gameplay_common::game::{execution_role::ExecutionRole, test_fixtures::fixture_root};
use sunrise_items::items::ItemStack;
use sunrise_sim::mobs::Who;
use sunrise_sim::projectiles::{Projectile, ProjectileKind};
use sunrise_sim::store::owner::EntityOwner;

const POS: [i32; 3] = [1, 64, 1];

/// The block a projectile of `kind` with `fire` ticks left leaves of `block`, and how many TNT are primed.
fn hit(
    game: &mut crate::game::ServerGame<'_>,
    lp: &mut crate::game::server_side::ServerTurn,
    kind: ProjectileKind,
    fire: i32,
    block: &str,
    set: &[(&str, &str)],
) -> (String, usize) {
    let registry = game.common.pack.assets.registry;
    let state = registry.default_state(&format!("minecraft:{block}"));
    let mut state = registry.state(state.unwrap()).unwrap().clone();
    for (key, value) in set {
        state.properties.insert((*key).into(), (*value).into());
    }
    let state = registry.resolve(&state).unwrap();
    lp.common
        .lv
        .world
        .set(POS[0], POS[1], POS[2], state)
        .unwrap();
    let mut p = Projectile::new(kind, Vec3::new(1.5, 65.0, 1.5), None);
    p.fire_ticks = fire;
    game.burning_projectile_hit(lp, &p, POS);
    let state = lp.common.lv.world.block(POS[0], POS[1], POS[2]);
    let state = game.common.pack.assets.registry.state(state).unwrap();
    let lit = state.properties.get("lit").map_or("", |lit| lit.as_str());
    let left = format!("{} {lit}", state.name);
    (left, lp.common.lv.bodies.tnts.iter().count())
}

#[test]
#[ignore = "daily"]
fn a_burning_projectile_lights_the_block_it_hits() {
    with_game(|game| {
        game.with_turn(|game, lp| {
            lp.common
                .lv
                .world
                .chunks
                .insert((0, 0), Arc::new(sunrise_level::chunk::Chunk::empty(0, 0)));
            lp.common
                .lv
                .block_ticks
                .add_empty_chunk(sunrise_core::position::ChunkPos::new(0, 0))
                .unwrap();
            for name in ["candle", "candle_cake", "campfire"] {
                for (fire, lit) in [(0, false), (20, true)] {
                    for kind in [ProjectileKind::SmallFireball, ProjectileKind::Snowball] {
                        let (left, _) = hit(game, lp, kind, fire, name, &[("lit", "false")]);
                        assert_eq!(left, format!("minecraft:{name} {lit}"));
                    }
                }
            }
            let wet = [("waterlogged", "true")];
            let (left, _) = hit(game, lp, ProjectileKind::SmallFireball, 20, "candle", &wet);
            assert_eq!(left, "minecraft:candle false");
            let tnt = hit(game, lp, ProjectileKind::SmallFireball, 0, "tnt", &[]);
            assert_eq!(tnt, ("minecraft:tnt ".into(), 0));
            let tnt = hit(game, lp, ProjectileKind::SmallFireball, 20, "tnt", &[]);
            assert_eq!(tnt, ("minecraft:air ".into(), 1));
        });
    });
}

/// The block left where a burning shot of guest 13's (`arrow` with its pickup
/// item, else a snowball) lands on `block` at `pos`.
fn guest_shot(
    game: &mut crate::game::ServerGame<'_>,
    lp: &mut crate::game::server_side::ServerTurn,
    arrow: Option<ItemStack>,
    block: &str,
    pos: [i32; 3],
) -> String {
    let registry = game.common.pack.assets.registry;
    let state = registry.default_state(&format!("minecraft:{block}"));
    let mut state = registry.state(state.unwrap()).unwrap().clone();
    if let Some(lit) = state.properties.get_mut("lit") {
        *lit = "false".into();
    }
    let state = registry.resolve(&state).unwrap();
    lp.common
        .lv
        .world
        .set(pos[0], pos[1], pos[2], state)
        .unwrap();
    let kind = match arrow {
        Some(_) => ProjectileKind::Arrow {
            base_damage: 2.0,
            critical: false,
            effect: None,
        },
        None => ProjectileKind::Snowball,
    };
    let [x, y, z] = pos.map(f64::from);
    let mut p = Projectile::new(kind, Vec3::new(x + 0.5, y + 1.5, z + 0.5), None);
    (p.owner, p.guest) = (Some(Who::Player), Some(13));
    p.owner_ref = Some(EntityOwner::new(13));
    match (p.arrow.as_mut(), arrow) {
        (Some(state), Some(item)) => {
            state.fire_ticks = 200;
            state.pickup_item = item;
        }
        _ => p.fire_ticks = 200,
    }
    // Its own seed: the UUID comes from it, and arrows stay.
    let seed = lp.common.lv.bodies.projectiles.iter().count() as i64;
    let random = EntityRandom::own(LegacyRandom::new(seed));
    let random = sunrise_sim::save::Constructed::from_random(random);
    let (key, _) = game
        .add_projectile(lp, p, Vec3::new(0.0, -2.0, 0.0), random)
        .unwrap();
    game.tick_projectile_body(lp, key).unwrap();
    let state = lp.common.lv.world.block(pos[0], pos[1], pos[2]);
    let state = game.common.pack.assets.registry.state(state).unwrap();
    let lit = state.properties.get("lit").map_or("", |lit| lit.as_str());
    format!("{} {lit}", &state.name["minecraft:".len()..])
}

/// Spawn protection, the world border and adventure mode hold back a player's
/// burning shots as they do the player, whatever `mob_griefing` says.
#[test]
#[ignore = "daily"]
fn a_players_burning_shot_changes_only_what_the_player_may() {
    mod_platform::__private::test_platform::install();
    with_guests_for_role(fixture_root(), ExecutionRole::DedicatedServer, |game| {
        game.with_turn(|game, lp| {
            let chunk = sunrise_level::chunk::Chunk::empty(0, 0);
            lp.common.lv.world.chunks.insert((0, 0), Arc::new(chunk));
            lp.common
                .lv
                .block_ticks
                .add_empty_chunk(sunrise_core::position::ChunkPos::new(0, 0))
                .unwrap();
            game.common.level.world_spawn = Some([0, 64, 0]);
            game.set_spawn_protection(4);
            game.server.lan.as_mut().unwrap().hub.ops.insert(12, 4);
            // Its own place for each shot: primed TNT stays and takes the next one.
            let mut column = 0;
            let mut place = |protected: bool| {
                column += 1;
                let [x, z] = [column % 4, column / 4 % 4];
                let y = 64 + column / 16 * 4;
                if protected {
                    [x, y, z]
                } else {
                    [x + 8, y, z + 8]
                }
            };
            let plain = || ItemStack::new("minecraft:arrow", 1);
            let mut wrong = Vec::new();
            let mut check = |what: &str, left: String, want: &str| {
                if left != want {
                    wrong.push(format!("{what}: {left}, not {want}"));
                }
            };
            for arrow in [Some(plain()), None] {
                let shot = if arrow.is_some() { "arrow" } else { "snowball" };
                for (block, kept, changed) in [
                    ("tnt", "tnt ", "air "),
                    ("campfire", "campfire false", "campfire true"),
                    ("decorated_pot", "decorated_pot ", "air "),
                    // Candles ask nobody.
                    ("candle", "candle true", "candle true"),
                ] {
                    let what = format!("{shot} on {block}");
                    let left = guest_shot(game, lp, arrow.clone(), block, place(true));
                    check(&format!("{what}, protected"), left, kept);
                    let left = guest_shot(game, lp, arrow.clone(), block, place(false));
                    check(&what, left, changed);
                    lp.common.lv.border.set_size(10.0).unwrap();
                    let left = guest_shot(game, lp, arrow.clone(), block, place(false));
                    check(&format!("{what}, past the border"), left, kept);
                    lp.common.lv.border.set_size(1000.0).unwrap();
                }
            }
            let mut breaks_tnt = plain();
            let tnt = Tag::List(vec![Tag::String("minecraft:tnt".into())]);
            breaks_tnt.data_mut().set_other(
                "minecraft:can_break",
                Some(Tag::compound([("blocks", tnt)])),
            );
            let lan = game.server.lan.as_ref().unwrap();
            let guest = game.server.players.by_conn_mut(lan, 13).unwrap();
            guest.mode_parts().set_mode(GameMode::Adventure);
            for (what, arrow, want) in [
                ("adventure arrow", Some(plain()), "tnt "),
                ("adventure arrow that breaks TNT", Some(breaks_tnt), "air "),
                ("adventure snowball", None, "tnt "),
            ] {
                let left = guest_shot(game, lp, arrow, "tnt", place(false));
                check(what, left, want);
            }
            assert!(wrong.is_empty(), "{wrong:#?}");
        });
    });
}
