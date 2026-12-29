//! End-to-end checks for content-declared `keep_block_entity_from` across ageing, waxing,
//! axe scraping, `/setblock`, lightning, non-opting content blocks, and vanilla copper groups;
//! and for the block entity a new block keeps but is not valid for, or that its old block lacked,
//! and for a kept one saved and loaded again, or cloned.
use crate::game::{
    ServerGame,
    native_entity_refs::tests::{run_fresh_cases, with_game_at},
    server_side::ServerTurn,
};
use mod_api::{
    BlockEdit, BlockPart, BlockRun, BlockUpdateFlags, Hooks, LevelWriteHost, ModEntry,
    OnPlaceEvent, Registrar,
};
use std::{fs, path::Path, sync::Arc};
use sunrise_core::{geometry::Vec3, nbt::Tag, position::BlockPos};
use sunrise_gameplay_common::game::{
    GameGameExt1 as _, SideGame as _, api_values::TryIntoApi as _,
    chat_common::ChatCommonGameExt1 as _,
    native_block_entity_read::NativeBlockEntityReadGameExt1 as _,
    native_entity_refs_common::NativeEntityRefsCommonGameExt1 as _,
    transactions::TransactionsGameExt as _,
};
use sunrise_items::items::ItemStack;
use sunrise_level::{
    chunk::Chunk,
    containers::{
        BlockEntity, ItemContainer, ItemContainerKind, ModBlockEntity, ModBlockEntityFields,
    },
};
use sunrise_sim::motion::PlayerMotion;
use sunrise_world::{
    level::{BlockMapValue, BlockMaps},
    registry::BlockStateId,
};

fn keep_be_root(dir: &Path) -> std::path::PathBuf {
    use sunrise_mod_package::{Package, content::Content};
    let path = dir.join("keepbe.smod");
    let manifest = "id = \"keepbe\"\nname = \"KeepBE\"\nversion = \"1.0\"\napi = \"0.2\"\nside = \"both\"\ncapabilities = [\"registries\"]\n";
    let files: &[(&str, &[u8])] = &[
        (
            "data/keepbe/sunrise/block/copper_box.json",
            br##"{"template":"minecraft:copper_chest","keep_block_entity_from":"#keepbe:boxes"}"##,
        ),
        (
            "data/keepbe/sunrise/block/exposed_box.json",
            br##"{"template":"minecraft:exposed_copper_chest","keep_block_entity_from":"#keepbe:boxes"}"##,
        ),
        (
            "data/keepbe/sunrise/block/waxed_box.json",
            br##"{"template":"minecraft:waxed_copper_chest","keep_block_entity_from":"#keepbe:boxes"}"##,
        ),
        (
            "data/keepbe/tags/block/boxes.json",
            br#"{"values":["keepbe:copper_box","keepbe:exposed_box","keepbe:waxed_box"]}"#,
        ),
        (
            "data/keepbe/sunrise/block/hopper_a.json",
            br##"{"template":"minecraft:hopper","keep_block_entity_from":"#keepbe:hoppers"}"##,
        ),
        (
            "data/keepbe/sunrise/block/hopper_b.json",
            br##"{"template":"minecraft:hopper","keep_block_entity_from":"#keepbe:hoppers"}"##,
        ),
        (
            "data/keepbe/tags/block/hoppers.json",
            br#"{"values":["keepbe:hopper_a","keepbe:hopper_b"]}"#,
        ),
        (
            "data/keepbe/sunrise/block/plain_a.json",
            br#"{"template":"minecraft:hopper"}"#,
        ),
        (
            "data/keepbe/sunrise/block/plain_b.json",
            br#"{"template":"minecraft:hopper"}"#,
        ),
        (
            "data/keepbe/sunrise/block/bare.json",
            br#"{"template":"minecraft:stone"}"#,
        ),
        (
            "data/keepbe/sunrise/block/vault.json",
            br##"{"template":"minecraft:stone","keep_block_entity_from":"#keepbe:vault_from"}"##,
        ),
        (
            "data/keepbe/tags/block/vault_from.json",
            br#"{"values":["keepbe:bare","keepbe:copper_box","minecraft:chest"]}"#,
        ),
        (
            "data/keepbe/sunrise/block/comparator_a.json",
            br#"{"template":"minecraft:comparator"}"#,
        ),
        (
            "data/keepbe/sunrise/block/comparator_b.json",
            br##"{"template":"minecraft:comparator","keep_block_entity_from":"#keepbe:comparators"}"##,
        ),
        (
            "data/keepbe/tags/block/comparators.json",
            br#"{"values":["keepbe:comparator_a"]}"#,
        ),
        (
            "data/keepbe/sunrise/block/chest_crate.json",
            br##"{"template":"minecraft:chest","keep_block_entity_from":"#keepbe:storage"}"##,
        ),
        (
            "data/keepbe/sunrise/block/trapped_crate.json",
            br##"{"template":"minecraft:trapped_chest","keep_block_entity_from":"#keepbe:storage"}"##,
        ),
        (
            "data/keepbe/sunrise/block/barrel_crate.json",
            br##"{"template":"minecraft:barrel","keep_block_entity_from":"#keepbe:storage"}"##,
        ),
        (
            "data/keepbe/tags/block/storage.json",
            br#"{"values":["minecraft:chest","minecraft:trapped_chest","minecraft:barrel"]}"#,
        ),
        (
            "data/keepbe/sunrise/block/mixed_crate.json",
            br##"{"template":"minecraft:trapped_chest","keep_block_entity_from":"#keepbe:storage"}"##,
        ),
        (
            "data/keepbe/sunrise/block/landing_crate.json",
            br##"{"template":"minecraft:trapped_chest","keep_block_entity_from":"#keepbe:crates"}"##,
        ),
        (
            "data/keepbe/tags/block/crates.json",
            br#"{"values":["keepbe:mixed_crate","keepbe:barrel_crate"]}"#,
        ),
    ];
    fs::write(&path, Package::write_files(manifest, files).unwrap()).unwrap();
    let package = Package::read(&path).unwrap();
    let mods = [sunrise_sim::mod_content::ContentMod {
        id: "keepbe".into(),
        content: Content::read(&path, &package.manifest).unwrap(),
        jars: Vec::new(),
    }];
    let base = crate::prepared_test_root::prepared_root(&[
        sunrise_core::prepared_test_support::SERVER_INPUTS,
        sunrise_core::prepared_test_support::WORLDGEN_INPUTS,
        &["gameplay-facts.json"],
    ]);
    sunrise_sim::mod_content::test_fixtures::resource_root_fixture(&base, dir, &mods, dir).unwrap()
}

/// Runs `test` in a level of the [`keep_be_root`] blocks: stone at y 63, air above, the origin's
/// chunk ticking. The type table it installs is the process's, so each test runs in its own.
fn with_keep_be_game(label: &str, test: impl FnOnce(&mut ServerGame<'_>, &mut ServerTurn)) {
    let mut types = sunrise_game_data::block_entity_types::BlockEntityTypes::new(
        [
            ("keepbe:copper_box".into(), "keepbe:box_be".into()),
            ("keepbe:exposed_box".into(), "keepbe:box_be".into()),
            ("keepbe:waxed_box".into(), "keepbe:box_be".into()),
            ("keepbe:hopper_a".into(), "keepbe:hopper_be".into()),
            ("keepbe:hopper_b".into(), "keepbe:hopper_be".into()),
            ("keepbe:plain_a".into(), "keepbe:plain_be".into()),
            ("keepbe:plain_b".into(), "keepbe:plain_be".into()),
            ("keepbe:vault".into(), "keepbe:vault_be".into()),
        ]
        .into(),
        vec![
            "keepbe:box_be".into(),
            "keepbe:hopper_be".into(),
            "keepbe:plain_be".into(),
            "keepbe:vault_be".into(),
            "minecraft:chest".into(),
            "minecraft:trapped_chest".into(),
            "minecraft:barrel".into(),
            "minecraft:comparator".into(),
        ],
        [
            "keepbe:box_be".into(),
            "keepbe:hopper_be".into(),
            "keepbe:plain_be".into(),
            "keepbe:vault_be".into(),
        ],
    );
    for (block, kind) in CRATES {
        types.template(block.into(), kind.into(), kind.into());
        types.add_valid(block, kind).unwrap();
    }
    // A trapped chest's of their own, and accepted for the other containers' as well.
    for block in ["keepbe:mixed_crate", "keepbe:landing_crate"] {
        let trapped = "minecraft:trapped_chest";
        types.template(block.into(), trapped.into(), trapped.into());
        for (_, kind) in CRATES {
            types.add_valid(block, kind).unwrap();
        }
    }
    for block in ["keepbe:comparator_a", "keepbe:comparator_b"] {
        let comparator = "minecraft:comparator";
        types.template(block.into(), comparator.into(), comparator.into());
        types.add_valid(block, comparator).unwrap();
    }
    sunrise_game_data::block_entity_types::install(types).unwrap();
    let dir = std::env::temp_dir().join(format!(
        "sunrise-keep-be-{label}-{}-{:?}",
        std::process::id(),
        std::thread::current().id()
    ));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).unwrap();
    let root = keep_be_root(&dir);

    with_game_at(root, |game| {
        game.with_turn(|game, lp| {
            game.build_registries();
            game.set_allow_commands(true);
            for x in -1..=1 {
                for z in -1..=1 {
                    let mut chunk = Chunk::empty(x, z);
                    chunk.lit = true;
                    lp.common.lv.world.chunks.insert((x, z), Arc::new(chunk));
                    lp.common
                        .lv
                        .block_ticks
                        .add_empty_chunk(BlockPos::new(x * 16, 0, z * 16).chunk())
                        .unwrap();
                }
            }
            game.hold_console_body(
                lp,
                Box::new(PlayerMotion::new(game.motion, Vec3::new(8.5, 64.0, 8.5))),
            );
            assert!(game.run_command(lp, "forceload add 0 0"));
            assert!(game.run_command(lp, "fill 0 63 0 15 63 15 stone"));
            game.update_chunk_tickets(lp);

            test(game, lp);
        });
    });
    let _ = fs::remove_dir_all(&dir);
}

const AT: [i32; 3] = [4, 64, 4];
const KEY: (i32, i32, i32) = (4, 64, 4);
/// What `/clone` copies to [`AT`].
const SOURCE: (i32, i32, i32) = (6, 64, 4);
const CLONE: &str = "clone 6 64 4 6 64 4 4 64 4";
/// The blocks on a 27-slot vanilla container's template, each with its block entity type.
const CRATES: [(&str, &str); 3] = [
    ("keepbe:chest_crate", "minecraft:chest"),
    ("keepbe:trapped_crate", "minecraft:trapped_chest"),
    ("keepbe:barrel_crate", "minecraft:barrel"),
];

fn state(game: &ServerGame<'_>, name: &str) -> BlockStateId {
    game.pack.assets.registry.default_state(name).unwrap()
}

/// Puts `name` at [`AT`] with a block entity holding 7 diamonds: a mod's of `kind`, or vanilla's.
fn seed(game: &ServerGame<'_>, lp: &mut ServerTurn, name: &str, kind: Option<&str>) {
    seed_at(game, lp, KEY, name, kind);
}

fn seed_at(
    game: &ServerGame<'_>,
    lp: &mut ServerTurn,
    pos: (i32, i32, i32),
    name: &str,
    kind: Option<&str>,
) {
    let world = &mut lp.common.lv.world;
    world.block_entities.remove(&pos);
    world.set(pos.0, pos.1, pos.2, state(game, name)).unwrap();
    let mut items = vec![None; 27];
    items[0] = Some(ItemStack::new("minecraft:diamond", 7));
    let entity = match (kind, kind.and_then(ItemContainerKind::of_type)) {
        (None, _) => return,
        (_, Some(kind)) => BlockEntity::Chest(ItemContainer { kind, items }),
        (Some(kind), None) => BlockEntity::Mod(Box::new(ModBlockEntity::new(
            kind.to_owned(),
            ModBlockEntityFields {
                items,
                ..Default::default()
            },
        ))),
    };
    world.block_entities.insert(pos, entity);
}

/// The type of the block entity at [`AT`], and the diamonds in its first slot.
fn entity(lp: &ServerTurn) -> Option<(String, u32)> {
    let entity = lp.common.lv.world.block_entities.get(&KEY)?;
    let first = entity.slots().first().cloned().flatten();
    Some((entity.id().to_owned(), first.map_or(0, |item| item.count)))
}

fn generation(lp: &ServerTurn) -> Option<u64> {
    lp.common.lv.world.block_entities.generation(&KEY)
}

/// The item entities in the level.
fn dropped(lp: &ServerTurn) -> usize {
    lp.common.lv.bodies.items.iter().len()
}

/// A mod's `Level::set_block` at [`AT`].
fn mod_set_block(game: &mut ServerGame<'_>, lp: &mut ServerTurn, name: &str) {
    let state = state(game, name).try_into_api().unwrap();
    let level = game.level(lp, "minecraft:overworld").unwrap();
    assert_eq!(
        level.set_block(&mut game.at(lp), AT, state, BlockUpdateFlags::NEIGHBORS),
        Ok(true)
    );
}

fn fresh_vault() -> Option<(String, u32)> {
    Some(("keepbe:vault_be".to_owned(), 0))
}

#[test]
#[ignore = "daily"]
fn content_keep_block_entity_from_preserves_items_across_transitions_and_preserves_vanilla_rules() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::content_keep_block_entity_from_preserves_items_across_transitions_and_preserves_vanilla_rules",
        "SUNRISE_KEEP_BE_SERVER_CHILD",
        &["keep_be"],
    ) {
        return;
    }
    with_keep_be_game("transitions", |game, lp| {
        let reg = &game.pack.assets.registry;
        let copper_box = reg.default_state("keepbe:copper_box").unwrap();
        let exposed_box = reg.default_state("keepbe:exposed_box").unwrap();
        let waxed_box = reg.default_state("keepbe:waxed_box").unwrap();
        let hopper_a = reg.default_state("keepbe:hopper_a").unwrap();
        let hopper_b = reg.default_state("keepbe:hopper_b").unwrap();
        let plain_a = reg.default_state("keepbe:plain_a").unwrap();
        let plain_b = reg.default_state("keepbe:plain_b").unwrap();
        let copper_chest = reg.default_state("minecraft:copper_chest").unwrap();
        let exposed_chest = reg.default_state("minecraft:exposed_copper_chest").unwrap();
        let statue = reg.default_state("minecraft:copper_golem_statue").unwrap();
        let weathered_statue = reg
            .default_state("minecraft:weathered_copper_golem_statue")
            .unwrap();
        let stone = reg.default_state("minecraft:stone").unwrap();

        // Verify directional keep_block_entity_from and vanilla groups directly.
        {
            let b = game.common.res.behaviours();
            assert!(!b.tags.copper_chests.contains(b.block(copper_box)));
            assert!(b.keeps_block_entity(copper_box, exposed_box));
            assert!(b.keeps_block_entity(exposed_box, waxed_box));
            assert!(b.keeps_block_entity(waxed_box, copper_box));
            assert!(b.keeps_block_entity(hopper_a, hopper_b));
            assert!(!b.keeps_block_entity(plain_a, plain_b));
            assert!(!b.keeps_block_entity(plain_a, hopper_a));
            assert!(!b.keeps_block_entity(hopper_a, plain_a));
            assert!(b.keeps_block_entity(copper_chest, exposed_chest));
            assert!(!b.keeps_block_entity(copper_chest, stone));
            assert!(b.keeps_block_entity(statue, weathered_statue));
            assert!(!b.keeps_block_entity(statue, stone));

            let rank = |name: &str| {
                b.table
                    .block_by_name(name)
                    .map_or(u32::MAX, |id| u32::from(id.0))
            };
            b.set_block_maps(Some(Arc::new(BlockMaps::from_values(
                [
                    (
                        "keepbe:copper_box",
                        BlockMapValue::Oxidizable {
                            next_oxidation_stage: "keepbe:exposed_box".into(),
                            generate_block_transform: true,
                        },
                    ),
                    (
                        "keepbe:copper_box",
                        BlockMapValue::Waxable {
                            waxed: "keepbe:waxed_box".into(),
                            generate_block_transform: true,
                        },
                    ),
                ],
                rank,
            ))));
        }

        let diamond = ItemStack::new("minecraft:diamond", 7);
        let at = [4, 64, 4];
        let key = (4, 64, 4);
        let seed_mod = |lp: &mut ServerTurn, state, be_type: &str, slots: usize| {
            lp.common.lv.world.set(4, 64, 4, state).unwrap();
            let mut items = vec![None; slots];
            items[0] = Some(diamond.clone());
            lp.common.lv.world.block_entities.insert(
                key,
                BlockEntity::Mod(Box::new(ModBlockEntity::new(
                    be_type.to_owned(),
                    ModBlockEntityFields {
                        items,
                        ..Default::default()
                    },
                ))),
            );
        };
        let seed_box = |lp: &mut ServerTurn, state, slots: usize| {
            lp.common.lv.world.set(4, 64, 4, state).unwrap();
            let mut inv = vec![None; slots];
            inv[0] = Some(diamond.clone());
            lp.common
                .lv
                .world
                .block_entities
                .insert(key, BlockEntity::Chest(inv.into()));
        };
        let slot0 = |lp: &ServerTurn| {
            lp.common
                .lv
                .world
                .block_entities
                .get(&key)
                .and_then(|e| e.slots().first().cloned().flatten())
        };

        // 1. Ageing via weathering_next keeps Mod block entity and items.
        seed_mod(lp, copper_box, "keepbe:box_be", 27);
        let next = game
            .common
            .res
            .behaviours()
            .weathering_next(copper_box)
            .unwrap();
        assert_eq!(next, exposed_box);
        game.level_set(lp, at, next).unwrap();
        assert_eq!(lp.common.lv.world.block(4, 64, 4), exposed_box);
        assert_eq!(slot0(lp), Some(diamond.clone()), "ageing keeps items");

        // 2. Axe scrape (oxidation step back) keeps items.
        let prev = game
            .common
            .res
            .behaviours()
            .weathering_previous(exposed_box)
            .unwrap();
        assert_eq!(prev, copper_box);
        game.level_set(lp, at, prev).unwrap();
        assert_eq!(lp.common.lv.world.block(4, 64, 4), copper_box);
        assert_eq!(slot0(lp), Some(diamond.clone()), "axe scrape keeps items");

        // 3. Honeycomb wax keeps items.
        let waxed = game
            .common
            .res
            .behaviours()
            .mapped_waxed(copper_box)
            .unwrap();
        assert_eq!(waxed, waxed_box);
        game.level_set(lp, at, waxed).unwrap();
        assert_eq!(lp.common.lv.world.block(4, 64, 4), waxed_box);
        assert_eq!(
            slot0(lp),
            Some(diamond.clone()),
            "honeycomb wax keeps items"
        );

        // 4. Axe wax-off keeps items.
        let unwaxed = game
            .common
            .res
            .behaviours()
            .mapped_unwaxed(waxed_box)
            .unwrap();
        assert_eq!(unwaxed, copper_box);
        game.level_set(lp, at, unwaxed).unwrap();
        assert_eq!(lp.common.lv.world.block(4, 64, 4), copper_box);
        assert_eq!(slot0(lp), Some(diamond.clone()), "axe wax-off keeps items");

        // 5. /setblock between opting blocks keeps Mod block entity and items.
        assert!(game.run_command(lp, "setblock 4 64 4 keepbe:exposed_box"));
        assert_eq!(lp.common.lv.world.block(4, 64, 4), exposed_box);
        assert_eq!(
            slot0(lp),
            Some(diamond.clone()),
            "/setblock keeps box items"
        );

        // 6. Lightning cleaning keeps items.
        game.with_level(lp, |b, level, ticks| {
            b.lightning_clear_copper(level, ticks, BlockPos::new(4, 64, 4));
        });
        assert_eq!(lp.common.lv.world.block(4, 64, 4), copper_box);
        assert_eq!(slot0(lp), Some(diamond.clone()), "lightning keeps items");

        // 7. Non-copper template (hopper) opting in keeps items across /setblock and level_set.
        seed_mod(lp, hopper_a, "keepbe:hopper_be", 5);
        game.level_set(lp, at, hopper_b).unwrap();
        assert_eq!(
            slot0(lp),
            Some(diamond.clone()),
            "hopper level_set keeps items"
        );
        assert!(game.run_command(lp, "setblock 4 64 4 keepbe:hopper_a"));
        assert_eq!(
            slot0(lp),
            Some(diamond.clone()),
            "hopper /setblock keeps items"
        );

        // 8. Content block that does NOT opt in still loses its block entity and items,
        // even when both blocks share the same BlockEntityType.
        seed_mod(lp, plain_a, "keepbe:plain_be", 5);
        game.level_set(lp, at, plain_b).unwrap();
        assert_eq!(
            slot0(lp),
            None,
            "non-opting content block loses items on level_set"
        );
        seed_mod(lp, plain_a, "keepbe:plain_be", 5);
        assert!(game.run_command(lp, "setblock 4 64 4 keepbe:plain_b"));
        assert_eq!(
            slot0(lp),
            None,
            "non-opting content block loses items on /setblock"
        );

        // 9. Vanilla copper chest & copper golem statue groups stay unchanged.
        seed_box(lp, copper_chest, 27);
        assert!(game.run_command(lp, "setblock 4 64 4 minecraft:exposed_copper_chest"));
        assert_eq!(
            slot0(lp),
            Some(diamond.clone()),
            "vanilla copper chest keeps items"
        );
        assert!(game.run_command(lp, "setblock 4 64 4 minecraft:stone"));
        assert!(lp.common.lv.world.block_entities.get(&key).is_none());

        lp.common.lv.world.set(4, 64, 4, statue).unwrap();
        lp.common.lv.world.block_entities.insert(
            key,
            BlockEntity::for_block("minecraft:copper_golem_statue").unwrap(),
        );
        let statue_gen = lp.common.lv.world.block_entities.generation(&key);
        assert!(game.run_command(
            lp,
            "setblock 4 64 4 minecraft:weathered_copper_golem_statue"
        ));
        assert_eq!(
            lp.common.lv.world.block_entities.generation(&key),
            statue_gen,
            "vanilla copper golem statue keeps its block entity"
        );
        assert!(game.run_command(lp, "setblock 4 64 4 minecraft:stone"));
        assert!(lp.common.lv.world.block_entities.get(&key).is_none());

        game.common.res.behaviours().set_block_maps(None);
    });
}

/// `LevelChunk.setBlockState`: a block that keeps the old block's entity
/// (`shouldChangedStateKeepBlockEntity`) but that entity is not valid for
/// (`BlockEntity.isValidBlockState`) removes it with no side effects and gets its own, as it does
/// when the old block had none, on every write path.
#[test]
#[ignore = "daily"]
fn a_kept_entity_not_valid_for_the_new_block_goes_without_drops_and_a_missing_one_is_made() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_kept_entity_not_valid_for_the_new_block_goes_without_drops_and_a_missing_one_is_made",
        "SUNRISE_KEEP_BE_MISMATCH_CHILD",
        &["mismatch"],
    ) {
        return;
    }
    with_keep_be_game("mismatch", |game, lp| {
        type Write = fn(&mut ServerGame<'_>, &mut ServerTurn, &str);
        let writes: [(&str, Write); 4] = [
            ("level_set", |game, lp, name| {
                let state = state(game, name);
                game.level_set(lp, AT, state).unwrap();
            }),
            ("Level::set_block", mod_set_block),
            ("/setblock", |game, lp, name| {
                assert!(game.run_command(lp, &format!("setblock 4 64 4 {name}")));
            }),
            ("/fill", |game, lp, name| {
                assert!(game.run_command(lp, &format!("fill 4 64 4 4 64 4 {name}")));
            }),
        ];
        for (path, write) in writes {
            for (old, kind) in [
                // Another mod type, and a vanilla container that would drop its items.
                ("keepbe:copper_box", Some("keepbe:box_be")),
                ("minecraft:chest", Some("minecraft:chest")),
                // In the tag, with no block entity.
                ("keepbe:bare", None),
            ] {
                seed(game, lp, old, kind);
                let custom_name = || sunrise_core::nbt::Tag::String("Larder".into());
                lp.common.lv.world.block_names.insert(KEY, custom_name());
                let before = generation(lp);
                write(game, lp, "keepbe:vault");
                assert_eq!(
                    lp.common.lv.world.block(4, 64, 4),
                    state(game, "keepbe:vault")
                );
                assert_eq!(entity(lp), fresh_vault(), "{path} from {old}");
                assert_ne!(generation(lp), before, "{path} from {old}");
                assert_eq!(dropped(lp), 0, "{path} from {old} drops nothing");
                assert_eq!(
                    lp.common.lv.world.block_names.get(&KEY),
                    None,
                    "{path} from {old} clears custom name"
                );
            }
            // The one it gets is its own: a write of the same block keeps it and its name.
            let own = generation(lp);
            let custom_name = sunrise_core::nbt::Tag::String("Larder".into());
            lp.common
                .lv
                .world
                .block_names
                .insert(KEY, custom_name.clone());
            let vault = state(game, "keepbe:vault");
            game.level_set(lp, AT, vault).unwrap();
            assert_eq!(generation(lp), own, "{path}");
            assert_eq!(
                lp.common.lv.world.block_names.get(&KEY),
                Some(&custom_name),
                "{path} keeps custom name on same block"
            );
        }

        // A block entity taken out for its own tick is kept, and goes back in after the write.
        seed(game, lp, "keepbe:copper_box", Some("keepbe:box_be"));
        let before = generation(lp);
        let (lease, taken) = lp.common.lv.world.block_entities.take(&KEY).unwrap();
        let exposed = state(game, "keepbe:exposed_box");
        game.level_set(lp, AT, exposed).unwrap();
        assert!(lp.common.lv.world.block_entities.is_taken(&KEY));
        assert!(lp.common.lv.world.block_entities.put(lease, taken));
        assert_eq!(entity(lp), Some(("keepbe:box_be".to_owned(), 7)));
        assert_eq!(generation(lp), before);

        // A comparator's stored output goes with its block entity, and stays with a kept one.
        let output = |lp: &ServerTurn| {
            let outputs = &lp.common.lv.block_ticks.comparator_outputs;
            outputs.get(&BlockPos::new(4, 64, 4)).copied()
        };
        seed(game, lp, "keepbe:comparator_a", None);
        (lp.common.lv.block_ticks.comparator_outputs).insert(BlockPos::new(4, 64, 4), 9);
        let kept = state(game, "keepbe:comparator_b");
        game.level_set(lp, AT, kept).unwrap();
        assert_eq!(output(lp), Some(9), "a kept comparator's output stays");
        let other = state(game, "keepbe:comparator_a");
        game.level_set(lp, AT, other).unwrap();
        assert_eq!(output(lp), None, "one not kept takes its output with it");

        // The same chest drops its items when the new block does not keep its block entity.
        seed(game, lp, "minecraft:chest", Some("minecraft:chest"));
        let stone = state(game, "minecraft:stone");
        game.level_set(lp, AT, stone).unwrap();
        assert_eq!(entity(lp), None);
        assert_eq!(dropped(lp), 1);
    });
}

/// The same rules for a mod's `set_block` in a transaction: the block entity is right as soon as
/// the write returns, the commit leaves it and drops nothing, and an abort puts the old one back.
#[test]
#[ignore = "daily"]
fn a_transactional_write_keeps_replaces_or_makes_the_block_entity_at_once() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_transactional_write_keeps_replaces_or_makes_the_block_entity_at_once",
        "SUNRISE_KEEP_BE_TRANSACTION_CHILD",
        &["transaction"],
    ) {
        return;
    }
    with_keep_be_game("transaction", |game, lp| {
        let kept = Some(("keepbe:box_be".to_owned(), 7));
        for (old, kind, new, expected) in [
            (
                "keepbe:copper_box",
                Some("keepbe:box_be"),
                "keepbe:exposed_box",
                kept,
            ),
            (
                "keepbe:copper_box",
                Some("keepbe:box_be"),
                "keepbe:vault",
                fresh_vault(),
            ),
            (
                "minecraft:chest",
                Some("minecraft:chest"),
                "keepbe:vault",
                fresh_vault(),
            ),
            ("keepbe:bare", None, "keepbe:vault", fresh_vault()),
        ] {
            let stays = new == "keepbe:exposed_box";
            for commit in [false, true] {
                let case = format!("{old} to {new}, commit {commit}");
                seed(game, lp, old, kind);
                let (before, first) = (entity(lp), generation(lp));
                let done = game.storage_transaction(lp, |game, lp, _| {
                    mod_set_block(game, lp, new);
                    assert_eq!(entity(lp), expected, "{case}: read right after the write");
                    assert_eq!(generation(lp) == first, stays, "{case}: in the transaction");
                    let level = game.level(lp, "minecraft:overworld").unwrap();
                    assert!(game.block_entity(lp, level, AT).is_some(), "{case}");
                    if commit { Ok(()) } else { Err(()) }
                });
                assert_eq!(done.is_ok(), commit);
                if commit {
                    assert_eq!(lp.common.lv.world.block(4, 64, 4), state(game, new));
                    assert_eq!(entity(lp), expected, "{case}");
                    assert_eq!(generation(lp) == first, stays, "{case}");
                } else {
                    assert_eq!(lp.common.lv.world.block(4, 64, 4), state(game, old));
                    assert_eq!(entity(lp), before, "{case}");
                    assert_eq!(generation(lp), first, "{case}");
                }
                assert_eq!(dropped(lp), 0, "{case} drops nothing");
            }
        }

        // Removed without side effects by the first write, the chest drops nothing for the next.
        seed(game, lp, "minecraft:chest", Some("minecraft:chest"));
        let done = game.storage_transaction(lp, |game, lp, _| {
            mod_set_block(game, lp, "keepbe:vault");
            mod_set_block(game, lp, "minecraft:stone");
            Ok::<_, ()>(())
        });
        assert_eq!(done, Ok(()));
        assert_eq!(entity(lp), None);
        assert_eq!(dropped(lp), 0);

        // A block that does not keep it drops the items once, at the commit.
        seed(game, lp, "minecraft:chest", Some("minecraft:chest"));
        let done = game.storage_transaction(lp, |game, lp, _| {
            mod_set_block(game, lp, "minecraft:stone");
            Ok::<_, ()>(())
        });
        assert_eq!(done, Ok(()));
        assert_eq!(dropped(lp), 1);
    });
}

/// Each write of a transaction ends the block entity its block does not keep; an abort restores it.
#[test]
#[ignore = "daily"]
fn a_transaction_keeps_a_block_entity_only_through_writes_that_each_keep_it() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_transaction_keeps_a_block_entity_only_through_writes_that_each_keep_it",
        "SUNRISE_KEEP_BE_CHAIN_CHILD",
        &["chain"],
    ) {
        return;
    }
    with_keep_be_game("chain", |game, lp| {
        let chest = "minecraft:chest";
        for (old, kind, writes, kept) in [
            (
                "keepbe:copper_box",
                "keepbe:box_be",
                &["keepbe:exposed_box"][..],
                true,
            ),
            (
                "keepbe:copper_box",
                "keepbe:box_be",
                &["keepbe:exposed_box", "keepbe:waxed_box"],
                true,
            ),
            (
                "keepbe:copper_box",
                "keepbe:box_be",
                &["minecraft:stone", "keepbe:exposed_box"],
                false,
            ),
            (
                "keepbe:copper_box",
                "keepbe:box_be",
                &["keepbe:exposed_box", "minecraft:stone", "keepbe:waxed_box"],
                false,
            ),
            (
                "keepbe:copper_box",
                "keepbe:box_be",
                &["keepbe:plain_a", "keepbe:exposed_box"],
                false,
            ),
            (
                "minecraft:copper_chest",
                chest,
                &["minecraft:stone", "minecraft:exposed_copper_chest"],
                false,
            ),
            (
                chest,
                chest,
                &["minecraft:stone", "keepbe:chest_crate"],
                false,
            ),
            (chest, chest, &["minecraft:stone", chest], false),
            (chest, chest, &["keepbe:chest_crate"], true),
        ] {
            let expected = |lp: &ServerTurn, case: &str| {
                let id = if kind == "keepbe:box_be" { kind } else { chest };
                let count = if kept { 7 } else { 0 };
                assert_eq!(entity(lp), Some((id.to_owned(), count)), "{case}");
            };
            // The same writes with no transaction say what the commit must leave and drop.
            seed(game, lp, old, Some(kind));
            let (first, before) = (generation(lp), dropped(lp));
            for name in writes {
                mod_set_block(game, lp, name);
            }
            let drops = dropped(lp) - before;
            let case = format!("{old} to {writes:?}");
            expected(lp, &case);
            assert_eq!(generation(lp) == first, kept, "{case}");
            assert_eq!(drops > 0, !kept && kind == chest, "{case}: {drops}");

            for (nested, commit) in [(false, true), (true, true), (false, false), (true, false)] {
                let case = format!("{case}, nested {nested}, commit {commit}");
                seed(game, lp, old, Some(kind));
                let (first, before) = (generation(lp), dropped(lp));
                let done = game.storage_transaction(lp, |game, lp, _| {
                    for name in writes {
                        if nested {
                            let written = game.storage_transaction(lp, |game, lp, _| {
                                mod_set_block(game, lp, name);
                                Ok::<_, ()>(())
                            });
                            assert_eq!(written, Ok(()));
                        } else {
                            mod_set_block(game, lp, name);
                        }
                    }
                    expected(lp, &format!("{case}: in the transaction"));
                    if commit { Ok(()) } else { Err(()) }
                });
                assert_eq!(done.is_ok(), commit);
                let landed = if commit {
                    writes[writes.len() - 1]
                } else {
                    old
                };
                assert_eq!(
                    lp.common.lv.world.block(4, 64, 4),
                    state(game, landed),
                    "{case}"
                );
                if commit {
                    expected(lp, &case);
                    assert_eq!(generation(lp) == first, kept, "{case}");
                    assert_eq!(dropped(lp) - before, drops, "{case}");
                } else {
                    assert_eq!(entity(lp).map(|(_, count)| count), Some(7), "{case}");
                    assert_eq!(generation(lp), first, "{case}");
                    assert_eq!(dropped(lp), before, "{case}");
                }
            }
        }

        // The engine's own writes stage no block entity: the commit makes the new one.
        for commit in [false, true] {
            seed(game, lp, chest, Some(chest));
            let (first, before) = (generation(lp), dropped(lp));
            let done = game.storage_transaction(lp, |game, lp, _| {
                game.journal_remove_block_entity(lp, KEY);
                for name in ["minecraft:stone", chest] {
                    let state = state(game, name);
                    assert!(game.journal_set_block(lp, AT, state));
                }
                if commit { Ok(()) } else { Err(()) }
            });
            assert_eq!(done.is_ok(), commit);
            let count = if commit { 0 } else { 7 };
            assert_eq!(entity(lp), Some((chest.to_owned(), count)), "{commit}");
            assert_eq!(generation(lp) == first, !commit, "{commit}");
            assert_eq!(dropped(lp), before, "{commit}");
        }

        // The comparator between them took its output with it.
        let at = BlockPos::new(4, 64, 4);
        seed(game, lp, "keepbe:comparator_a", None);
        (lp.common.lv.block_ticks.comparator_outputs).insert(at, 9);
        let done = game.storage_transaction(lp, |game, lp, _| {
            mod_set_block(game, lp, "minecraft:stone");
            mod_set_block(game, lp, "keepbe:comparator_b");
            Ok::<_, ()>(())
        });
        assert_eq!(done, Ok(()));
        assert_eq!(lp.common.lv.block_ticks.comparator_outputs.get(&at), None);
    });
}

/// `BlockEntityType.isValid`: a kept container stays only under a block of its own type.
#[test]
#[ignore = "daily"]
fn a_container_keeps_only_a_block_entity_of_its_own_type() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_container_keeps_only_a_block_entity_of_its_own_type",
        "SUNRISE_KEEP_BE_CONTAINER_CHILD",
        &["container"],
    ) {
        return;
    }
    with_keep_be_game("container", |game, lp| {
        type Write = fn(&mut ServerGame<'_>, &mut ServerTurn, &str);
        let writes: [(&str, Write); 5] = [
            ("level_set", |game, lp, name| {
                let state = state(game, name);
                game.level_set(lp, AT, state).unwrap();
            }),
            ("Level::set_block", mod_set_block),
            ("a transaction", |game, lp, name| {
                let done = game.storage_transaction(lp, |game, lp, _| {
                    mod_set_block(game, lp, name);
                    Ok::<_, ()>(())
                });
                assert_eq!(done, Ok(()));
            }),
            ("/setblock", |game, lp, name| {
                assert!(game.run_command(lp, &format!("setblock 4 64 4 {name}")));
            }),
            ("/fill", |game, lp, name| {
                assert!(game.run_command(lp, &format!("fill 4 64 4 4 64 4 {name}")));
            }),
        ];
        for (path, write) in writes {
            for old in [
                "minecraft:chest",
                "minecraft:trapped_chest",
                "minecraft:barrel",
            ] {
                for (new, kind) in CRATES {
                    let case = format!("{path}: {old} to {new}");
                    seed(game, lp, old, Some(old));
                    let (first, before) = (generation(lp), dropped(lp));
                    write(game, lp, new);
                    let kept = kind == old;
                    let count = entity(lp).map(|(_, count)| count);
                    assert_eq!(count, Some(if kept { 7 } else { 0 }), "{case}");
                    assert_eq!(generation(lp) == first, kept, "{case}");
                    assert_eq!(dropped(lp), before, "{case} drops nothing");
                }
                // Vanilla's own keep nothing of each other.
                for (_, new) in CRATES {
                    if new != old {
                        seed(game, lp, old, Some(old));
                        write(game, lp, new);
                        let count = entity(lp).map(|(_, count)| count);
                        assert_ne!(count, Some(7), "{path}: {old} to {new}");
                    }
                }
            }
        }
    });
}

/// Saves the origin's chunk, drops it and everything kept beside it, and loads it again. Returns
/// the block entity compound saved for [`AT`].
fn save_and_reload(game: &mut ServerGame<'_>, lp: &mut ServerTurn) -> Tag {
    use sunrise_sim::save;
    let registry = game.pack.assets.registry;
    let batch = game.with_entities(lp, lp.common.lv.world.chunks.get(&(0, 0)));
    let encoded = save::encode(&batch[0], registry, world_biomes!(game), game.res.items());
    let restored = save::decode(&encoded, registry, world_biomes!(game)).unwrap();

    let world = &mut lp.common.lv.world;
    world.block_entities.clear();
    world.chunks.remove(&(0, 0));
    lp.common.lv.block_ticks.comparator_outputs.clear();
    for (pos, entity) in &restored.block_entities {
        world.block_entities.insert(*pos, entity.clone());
    }
    world.chunks.insert((0, 0), Arc::new(restored));
    game.register_chunk_ticks(lp, (0, 0));

    let Some(Tag::List(tags)) = encoded.tag.get("block_entities") else {
        panic!("no block entities saved")
    };
    let at = |tag: &&Tag| {
        ["x", "y", "z"].map(|axis| tag.get(axis).cloned()) == AT.map(|v| Some(Tag::Int(v)))
    };
    tags.iter().find(at).expect("a block entity saved").clone()
}

/// `BlockEntity.saveWithFullMetadata` and `loadStatic`: a block entity is saved and loaded by its
/// own type, whatever the template of the block that kept it.
#[test]
#[ignore = "daily"]
fn a_kept_container_is_saved_and_loaded_with_its_own_type() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_kept_container_is_saved_and_loaded_with_its_own_type",
        "SUNRISE_KEEP_BE_RELOAD_CHILD",
        &["reload"],
    ) {
        return;
    }
    with_keep_be_game("reload", |game, lp| {
        for (_, kind) in CRATES {
            seed(game, lp, kind, Some(kind));
            let held = Some((kind.to_owned(), 7));
            mod_set_block(game, lp, "keepbe:mixed_crate");
            assert_eq!(entity(lp), held, "{kind} kept");

            let saved = save_and_reload(game, lp);
            assert_eq!(saved.get("id"), Some(&Tag::String(kind.into())));
            assert_eq!(
                lp.common.lv.world.block(4, 64, 4),
                state(game, "keepbe:mixed_crate")
            );
            assert_eq!(entity(lp), held, "{kind} loaded");

            // The loaded one is still valid for the next block that keeps it.
            let loaded = generation(lp);
            mod_set_block(game, lp, "keepbe:landing_crate");
            assert_eq!(entity(lp), held, "{kind} kept again");
            assert_eq!(generation(lp), loaded, "{kind}");
        }

        // A block that made its own saves its template's.
        seed(game, lp, "minecraft:stone", None);
        mod_set_block(game, lp, "keepbe:mixed_crate");
        let own = Some(("minecraft:trapped_chest".to_owned(), 0));
        assert_eq!(entity(lp), own);
        save_and_reload(game, lp);
        assert_eq!(entity(lp), own);
    });
}

/// `ComparatorBlockEntity.saveAdditional` and `loadAdditional`: a mod's comparator keeps its
/// output over a save as the vanilla one does.
#[test]
#[ignore = "daily"]
fn a_mod_comparator_saves_and_loads_its_output() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_mod_comparator_saves_and_loads_its_output",
        "SUNRISE_KEEP_BE_COMPARATOR_CHILD",
        &["comparator"],
    ) {
        return;
    }
    with_keep_be_game("comparator", |game, lp| {
        let at = BlockPos::new(4, 64, 4);
        seed(game, lp, "keepbe:comparator_a", None);
        lp.common.lv.block_ticks.comparator_outputs.insert(at, 9);
        let kept = state(game, "keepbe:comparator_b");
        game.level_set(lp, AT, kept).unwrap();

        let saved = save_and_reload(game, lp);
        assert_eq!(
            saved.get("id"),
            Some(&Tag::String("minecraft:comparator".into()))
        );
        assert_eq!(saved.get("OutputSignal"), Some(&Tag::Int(9)));
        assert_eq!(
            lp.common.lv.block_ticks.comparator_outputs.get(&at),
            Some(&9)
        );
        let data = game.block_entity_nbt(lp, AT).expect("a comparator's data");
        assert_eq!(data.get("OutputSignal"), Some(&Tag::Int(9)));
    });
}

/// Puts the block it names where `keepbe:barrel_crate` was just placed.
#[derive(Clone)]
struct Landing(&'static str);

#[mod_api::sunrise_part]
impl BlockPart for Landing {
    fn on_place(&self, level: &mut dyn LevelWriteHost, event: &mut OnPlaceEvent) {
        let p = event.pos;
        let landing = level.block_state_id(self.0).expect("the landing crate");
        level.set_block([p.x, p.y, p.z], landing, BlockUpdateFlags::NEIGHBORS);
    }
}

#[mod_api::__subscriptions]
impl Hooks for Landing {
    fn register(&self, r: &mut dyn Registrar, _: &mod_api::RegistrationContext) {
        let crate_block = r.block_key("keepbe:barrel_crate");
        r.block_part(crate_block, self.clone());
    }
}

/// `LevelChunk.setBlockState` checks a kept block entity against the block that is there after
/// `onPlace`: a chest's, not valid for the barrel crate, is for the crate that one turns into.
#[test]
#[ignore = "daily"]
fn a_command_checks_a_kept_block_entity_after_on_place() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_command_checks_a_kept_block_entity_after_on_place",
        "SUNRISE_KEEP_BE_ON_PLACE_CHILD",
        &["on_place"],
    ) {
        return;
    }
    let landing = Landing("keepbe:landing_crate");
    let mods: mod_api::Mods = vec![ModEntry::new("landing", Box::new(landing))].into();
    sunrise_gameplay_common::game::api_values::install_parts(&mods).unwrap();
    mod_platform::testing::with_mods(mods, || {
        with_keep_be_game("on_place", |game, lp| {
            let chest = "minecraft:chest";
            for command in [
                "setblock 4 64 4 keepbe:barrel_crate",
                "fill 4 64 4 4 64 4 keepbe:barrel_crate",
            ] {
                seed(game, lp, chest, Some(chest));
                let first = generation(lp);
                assert!(game.run_command(lp, command));
                assert_eq!(
                    lp.common.lv.world.block(4, 64, 4),
                    state(game, "keepbe:landing_crate"),
                    "{command}"
                );
                assert_eq!(entity(lp), Some((chest.to_owned(), 7)), "{command}");
                assert_eq!(generation(lp), first, "{command}");
                assert_eq!(dropped(lp), 0, "{command}");
            }
        });
    });
}

/// `CloneCommands`: the cloned data is saved with the type of the block `onPlace` left there.
#[test]
#[ignore = "daily"]
fn a_clone_loads_into_the_block_entity_of_the_block_on_place_left() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_clone_loads_into_the_block_entity_of_the_block_on_place_left",
        "SUNRISE_KEEP_BE_CLONE_ON_PLACE_CHILD",
        &["clone_on_place"],
    ) {
        return;
    }
    let landing = Landing("keepbe:trapped_crate");
    let mods: mod_api::Mods = vec![ModEntry::new("landing", Box::new(landing))].into();
    sunrise_gameplay_common::game::api_values::install_parts(&mods).unwrap();
    mod_platform::testing::with_mods(mods, || {
        with_keep_be_game("clone_on_place", |game, lp| {
            let (source, barrel) = ("keepbe:barrel_crate", "minecraft:barrel");
            seed_at(game, lp, SOURCE, source, Some(barrel));
            assert!(game.run_command(lp, "data merge block 6 64 4 {CustomName:\"Box\"}"));
            let components = Tag::compound([(
                "minecraft:custom_data",
                Tag::compound([("mark", Tag::Int(3))]),
            )]);
            let world = &mut lp.common.lv.world;
            let mut extras = world.block_entity_extras(SOURCE);
            extras.source = Some(Tag::compound([
                ("id", Tag::String(barrel.into())),
                ("x", Tag::Int(SOURCE.0)),
                ("y", Tag::Int(SOURCE.1)),
                ("z", Tag::Int(SOURCE.2)),
                ("components", components.clone()),
            ]));
            world.set_block_entity_extras(SOURCE, extras);

            assert!(game.run_command(lp, CLONE));
            let landed = state(game, "keepbe:trapped_crate");
            let held = Some(("minecraft:trapped_chest".to_owned(), 7));
            assert_eq!(lp.common.lv.world.block(4, 64, 4), landed);
            assert_eq!(entity(lp), held, "cloned");
            assert_eq!(dropped(lp), 0);

            let saved = save_and_reload(game, lp);
            assert_eq!(
                saved.get("id"),
                Some(&Tag::String("minecraft:trapped_chest".into()))
            );
            assert_eq!(saved.get("CustomName"), Some(&Tag::String("Box".into())));
            assert_eq!(saved.get("components"), Some(&components));
            assert_eq!(lp.common.lv.world.block(4, 64, 4), landed);
            assert_eq!(entity(lp), held, "loaded");
        });
    });
}

/// `CloneCommands`: a kept block entity is cloned into one of the new block's own type.
#[test]
#[ignore = "daily"]
fn a_clone_of_a_kept_container_has_the_new_blocks_type() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_clone_of_a_kept_container_has_the_new_blocks_type",
        "SUNRISE_KEEP_BE_CLONE_KEPT_CHILD",
        &["clone_kept"],
    ) {
        return;
    }
    with_keep_be_game("clone_kept", |game, lp| {
        let (block, own) = ("keepbe:mixed_crate", "minecraft:trapped_chest");
        for (_, kind) in CRATES {
            for (old, old_kind) in [
                ("minecraft:air", None),
                ("minecraft:barrel", Some("minecraft:barrel")),
                (block, Some("minecraft:chest")),
            ] {
                let case = format!("{kind} under {block} over {old}");
                seed_at(game, lp, SOURCE, block, Some(kind));
                lp.common.lv.world.block_entities.remove(&KEY);
                seed(game, lp, old, old_kind);
                let before = generation(lp);
                assert!(game.run_command(lp, CLONE), "{case}");
                let held = Some((own.to_owned(), 7));
                assert_eq!(entity(lp), held, "{case}");
                assert_ne!(generation(lp), before, "{case}: a new block entity");
                assert_eq!(dropped(lp), 0, "{case}");
                let source = lp.common.lv.world.block_entities.get(&SOURCE).unwrap();
                assert_eq!(source.id(), kind, "{case}: the source keeps its own");

                let saved = save_and_reload(game, lp);
                assert_eq!(saved.get("id"), Some(&Tag::String(own.into())), "{case}");
                assert_eq!(
                    lp.common.lv.world.block(4, 64, 4),
                    state(game, block),
                    "{case}"
                );
                assert_eq!(entity(lp), held, "{case}, loaded");
            }
        }
    });
}

/// `edit_blocks` with a position written twice: the later write keeps what the first one made, and
/// the cells after it get their own.
#[test]
#[ignore = "daily"]
fn a_bulk_edit_decides_each_write_of_a_position_in_order() {
    if run_fresh_cases(
        "game::server_side::keep_block_entity_tests::a_bulk_edit_decides_each_write_of_a_position_in_order",
        "SUNRISE_KEEP_BE_BULK_CHILD",
        &["bulk"],
    ) {
        return;
    }
    with_keep_be_game("bulk", |game, lp| {
        const BESIDE: (i32, i32, i32) = (5, 64, 4);
        let api = |name| state(game, name).try_into_api().unwrap();
        let run = |(x, y, z), block| BlockRun {
            x,
            y,
            z,
            block,
            height: 1,
            surface: None,
            only: None,
        };
        let edit = BlockEdit {
            palette: vec![
                api("minecraft:copper_chest"),
                api("minecraft:exposed_copper_chest"),
                api("minecraft:hopper"),
            ],
            filters: vec![],
            runs: vec![run(KEY, 0), run(KEY, 1), run(BESIDE, 2)],
        };
        for transaction in [false, true] {
            seed(game, lp, "minecraft:stone", None);
            let world = &mut lp.common.lv.world;
            world.block_entities.remove(&BESIDE);
            let stone = state(game, "minecraft:stone");
            world.set(BESIDE.0, BESIDE.1, BESIDE.2, stone).unwrap();
            let level = game.level(lp, "minecraft:overworld").unwrap();
            if transaction {
                let done = game.storage_transaction(lp, |game, lp, _| {
                    assert_eq!(level.edit_blocks(&mut game.at(lp), &edit), Ok(3));
                    Ok::<_, ()>(())
                });
                assert_eq!(done, Ok(()));
            } else {
                assert_eq!(level.edit_blocks(&mut game.at(lp), &edit), Ok(3));
            }
            for (pos, block, kind, slots) in [
                (KEY, "minecraft:exposed_copper_chest", "minecraft:chest", 27),
                (BESIDE, "minecraft:hopper", "minecraft:hopper", 5),
            ] {
                let world = &lp.common.lv.world;
                assert_eq!(world.block(pos.0, pos.1, pos.2), state(game, block));
                let entity = world.block_entities.get(&pos).expect(block);
                assert_eq!(entity.id(), kind, "{block}, transaction {transaction}");
                assert_eq!(entity.slots().len(), slots, "{block}");
            }
        }
    });
}
