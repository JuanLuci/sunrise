//! What `/summon` gives an area effect cloud and an ominous item spawner beyond their own fields (`Entity.load`).
use crate::game::{
    ServerGame,
    commands::data::{DataRef, entity_key},
    native_entity_refs::tests::with_game_at,
    persist::EntitySnapshot,
    server_side::ServerTurn,
};
use std::collections::HashSet;
use sunrise_core::nbt::Tag;
use sunrise_core::prepared_test_support::{SERVER_INPUTS, WORLDGEN_INPUTS};
use sunrise_gameplay_common::game::commands_common::{CommandsCommonGameExt2 as _, Target};
use sunrise_sim::store::base::SHARED_FLAG_GLOWING;

fn tags(tag: Option<&Tag>) -> Vec<String> {
    let Some(Tag::List(tags)) = tag else {
        return Vec::new();
    };
    let mut names: Vec<_> = tags
        .iter()
        .map(|t| match t {
            Tag::String(name) => name.to_string_lossy(),
            other => panic!("{other:?}"),
        })
        .collect();
    names.sort_unstable();
    names
}

/// The tags `/data get` shows and those the chunk is saved with.
fn shown_and_saved(game: &mut ServerGame<'_>, lp: &mut ServerTurn, t: Target) -> [Vec<String>; 2] {
    let read = game.data_of(lp, &DataRef::Entity(t)).unwrap();
    let uuid = sunrise_sim::entity_nbt::uuid(&read);
    let (chunks, failed) =
        game.snapshot_entity_chunks(lp, &HashSet::from([(0, 0)]), EntitySnapshot::Save);
    assert!(failed.is_empty());
    let saved = chunks
        .iter()
        .flat_map(|(_, tags)| tags)
        .find(|tag| sunrise_sim::entity_nbt::uuid(tag) == uuid)
        .expect("saved with its chunk");
    [tags(read.get("Tags")), tags(saved.get("Tags"))]
}

#[test]
#[ignore = "daily"]
fn a_summoned_cloud_and_item_spawner_keep_their_tags_and_name() {
    let root = crate::prepared_test_root::prepared_root(&[WORLDGEN_INPUTS, SERVER_INPUTS]);
    with_game_at(root, |game| {
        game.with_turn(|game, lp| {
            for (kind, own) in [
                ("minecraft:area_effect_cloud", "Duration:600"),
                (
                    "minecraft:ominous_item_spawner",
                    r#"spawn_item_after_ticks:500L,item:{id:"minecraft:stone",count:1}"#,
                ),
            ] {
                let nbt = format!(r#"{{{own},Tags:["a","b"],CustomName:"Cloudy",Glowing:1b}}"#);
                let t = game
                    .summon_with_nbt(lp, kind, [4.5, 200.0, 4.5], &nbt)
                    .unwrap()
                    .expect("it is live");
                assert_eq!(game.target_base_name(lp, t).plain(), "Cloudy", "{kind}");
                assert_eq!(
                    shown_and_saved(game, lp, t),
                    [["a", "b"], ["a", "b"]],
                    "{kind}"
                );
                let base = entity_key(lp, t.entity_id().unwrap())
                    .and_then(|key| lp.common.lv.store.base(key))
                    .unwrap();
                assert!(
                    base.synced().shared_flag(SHARED_FLAG_GLOWING),
                    "{kind} glows"
                );
                game.with_live_tags(lp, t, |live| live.remove(&"a".into()));
                assert_eq!(shown_and_saved(game, lp, t), [["b"], ["b"]], "{kind}");
            }
        });
    });
}
