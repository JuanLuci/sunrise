//! A world's own block tags reach the block rules at open and with each reload.
use super::*;
use mod_api::{DataPackFilesEvent, ServerHost};
use sunrise_gameplay::game::{ServerGame, server_side::ServerTurn};

fn add(tag: &str, block: &str) -> (String, String) {
    let values = format!(r#"{{"values":["minecraft:{block}"]}}"#);
    (tag.to_owned(), values)
}

/// A native mod that makes gold hold sugar cane while its switch is on.
struct Tags(Arc<AtomicBool>);
#[mod_api::__subscriptions]
impl Hooks for Tags {
    fn data_pack_files(&self, _: &mut dyn ServerHost, event: &mut DataPackFilesEvent<'_>) {
        if self.0.load(Ordering::SeqCst) {
            let (tag, values) = add("supports_sugar_cane", "gold_block");
            let key = format!("tags/minecraft:block/{tag}");
            event.files.push((key, values.into_bytes()));
        }
    }
}

/// Opens `root` over the prepared game, with chunk (0, 0) empty.
fn with_prepared_world(root: &Path, test: impl FnOnce(&mut ServerGame<'_>, &mut ServerTurn)) {
    let prepared = crate::prepared_test_root::prepared_root(&[]);
    sunrise_gameplay::game::native_entity_refs::tests::with_game_at(prepared, |game| {
        game.with_turn(|game, lp| {
            game.load_world(lp, request(root)).unwrap();
            let chunk = Arc::new(sunrise_level::chunk::Chunk::empty(0, 0));
            lp.common.lv.world.chunks.insert((0, 0), chunk);
            test(game, lp);
        });
    });
}

/// Whether gold holds sugar cane, and whether a full chest set to a copper chest keeps its items.
fn rules(game: &mut ServerGame<'_>, lp: &mut ServerTurn) -> (bool, bool) {
    let b = game.res.behaviours();
    let gold = b.table.block_by_name("minecraft:gold_block").unwrap();
    let cane = b.tags.supports_sugar_cane.contains(gold);
    game.run_command(lp, "setblock 4 100 4 minecraft:air");
    for command in [
        "setblock 4 100 4 minecraft:chest",
        "item replace block 4 100 4 container.0 with minecraft:stick",
        "setblock 4 100 4 minecraft:copper_chest",
    ] {
        assert!(game.run_command(lp, command), "{command}");
    }
    let entity = lp.common.lv.world.block_entities.get(&[4, 100, 4].into());
    let kept = entity.is_some_and(|chest| chest.slots().iter().flatten().count() == 1);
    (cane, kept)
}

fn on_prepared_tags(game: &ServerGame<'_>) -> bool {
    std::ptr::eq(game.res.behaviours(), game.res.prepared().behaviours())
}

#[test]
#[ignore = "daily"]
fn a_packs_block_tags_follow_open_disable_enable_and_reload() {
    let scratch = tempfile::tempdir().unwrap();
    let pack = scratch.path().join("datapacks/ground");
    let tag = |name: &str| pack.join(format!("data/minecraft/tags/block/{name}.json"));
    let write = |path: &Path, text: &str| {
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, text).unwrap();
    };
    write(
        &pack.join("pack.mcmeta"),
        r#"{"pack":{"description":"fixture","min_format":94,"max_format":94}}"#,
    );
    for (name, values) in [
        add("supports_sugar_cane", "gold_block"),
        add("copper_chests", "chest"),
    ] {
        write(&tag(&name), &values);
    }
    with_prepared_world(scratch.path(), |game, lp| {
        assert_eq!(rules(game, lp), (true, true), "at open");
        assert!(game.run_command(lp, "datapack disable \"file/ground\""));
        assert_eq!(rules(game, lp), (false, false), "disabled");
        assert!(on_prepared_tags(game));
        assert!(game.run_command(lp, "datapack enable \"file/ground\""));
        assert_eq!(rules(game, lp), (true, true), "enabled");
        std::fs::remove_file(tag("copper_chests")).unwrap();
        assert!(game.run_command(lp, "reload"));
        assert_eq!(rules(game, lp), (true, false), "one tag less");
        game.finish_close_world_server().unwrap();
        assert!(on_prepared_tags(game), "the closed world's tags are gone");
    });
}

#[test]
#[ignore = "daily"]
fn a_mods_block_tags_reach_the_block_rules_and_no_pack_builds_none() {
    let on = Arc::new(AtomicBool::new(false));
    let mods = vec![ModEntry::new("ground", Box::new(Tags(on.clone())))];
    let scratch = tempfile::tempdir().unwrap();
    mod_platform::testing::with_mods(mods.into(), || {
        with_prepared_world(scratch.path(), |game, lp| {
            assert!(on_prepared_tags(game));
            assert_eq!(rules(game, lp), (false, false));
            on.store(true, Ordering::SeqCst);
            assert!(game.run_command(lp, "reload"));
            assert_eq!(rules(game, lp), (true, false));
            on.store(false, Ordering::SeqCst);
            assert!(game.run_command(lp, "reload"));
            assert!(on_prepared_tags(game));
        });
    });
}
