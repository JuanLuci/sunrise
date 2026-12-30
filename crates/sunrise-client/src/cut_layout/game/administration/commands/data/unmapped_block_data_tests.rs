//! Comparators and decorated pots, whose block entities are in no level map, keep their data through
//! the commands and the item that place them.
use sunrise_core::nbt::{Tag, parse_snbt};
use sunrise_gameplay::game::commands::data::DataRef;
use sunrise_gameplay::game::game_tests::tests::server_game;
use sunrise_gameplay_common::game::chat_common::ChatCommonGameExt1 as _;

#[test]
#[ignore = "daily"]
fn a_comparator_and_a_pot_keep_components_and_clones_of_them_too() {
    let mut resources = None;
    let mut fixture = server_game(&mut resources);
    let game = fixture.game_mut();
    game.with_turn(|game, lp| {
        game.build_registries();
        game.set_allow_commands(true);
        assert!(game.run_command(lp, "fill 0 199 0 15 199 15 stone"));
        let kept = |text: &str| Some(parse_snbt(text).unwrap().0);
        for block in ["comparator", "decorated_pot"] {
            let set = format!("setblock 4 200 4 {block}{{components:{{repair_cost:5}}}}");
            assert!(game.run_command(lp, &set));
            assert!(game.run_command(lp, "clone 4 200 4 4 200 4 6 200 4"));
            for at in [[4, 200, 4], [6, 200, 4]] {
                let data = game.data_of(lp, &DataRef::Block(at)).unwrap();
                let wanted = kept("{\"minecraft:repair_cost\":5}");
                assert_eq!(data.get("components"), wanted.as_ref(), "{block} {at:?}");
            }
            // The next block there starts without them.
            assert!(game.run_command(lp, "setblock 4 200 4 air"));
            assert!(game.run_command(lp, &format!("setblock 4 200 4 {block}")));
            let data = game.data_of(lp, &DataRef::Block([4, 200, 4])).unwrap();
            assert_eq!(data.get("components"), kept("{}").as_ref(), "{block}");
        }
        assert!(game.run_command(
            lp,
            "setblock 4 200 4 decorated_pot{sherds:{front:\"brick\"},item:{id:\"stone\",count:3}}"
        ));
        assert!(game.run_command(lp, "clone 4 200 4 4 200 4 6 200 4"));
        let clone = game.data_of(lp, &DataRef::Block([6, 200, 4])).unwrap();
        assert_eq!(
            clone.get("item").and_then(|item| item.get("count")),
            Some(&Tag::Int(3))
        );
        assert!(clone.get("sherds").is_some());
    });
}
