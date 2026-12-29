use super::*;
use serde_json::json;

struct Declares;
#[mod_api::__subscriptions]
impl mod_api::Hooks for Declares {
    fn register(&self, r: &mut dyn mod_api::Registrar, _: &mod_api::RegistrationContext) {
        r.register_world_clock("dungeon");
    }
}

fn items() -> Items {
    let mut items = Items::empty();
    let registry = |id: &str| json!({"ids": [id], "tags": []});
    items.component_registry = Arc::new(sunrise_game_data::registries::Registries::from_export(
        &json!({"by_registry": {
            "minecraft:item": registry("minecraft:stick"),
            "minecraft:sound_event": registry("minecraft:ui.button.click"),
            "minecraft:trigger_type": registry("minecraft:tick"),
            "minecraft:worldgen/feature_type": registry("minecraft:tree"),
        }}),
    ));
    items
}

/// A sound or a trigger a mod names is in no list, so any name may be a mod's once there is one.
#[test]
fn names_of_mods_are_known_only_with_mods() {
    let items = items();
    for (kind, own) in [
        ("item", "minecraft:stick"),
        ("sound_event", "minecraft:ui.button.click"),
        ("trigger_type", "minecraft:tick"),
        ("worldgen/feature_type", "minecraft:tree"),
    ] {
        let loose = matches!(kind, "sound_event" | "trigger_type");
        for modded in [false, true] {
            let known = |id| known_without_file(&items, modded, kind, id);
            assert_eq!(known(own), Some(true), "{kind}");
            let other = (!modded || !loose).then_some(false);
            assert_eq!(known("sample:other"), other, "{kind}");
        }
    }
}

#[test]
fn a_clock_a_mod_registers_is_known() {
    let known = |id: &str| known_without_file(&items(), true, "world_clock", id) == Some(true);
    assert!(!known("sample:dungeon"));
    let mods = vec![mod_api::ModEntry::new("sample", Box::new(Declares))].into();
    mod_platform::testing::with_registered_mods(mods, || {
        assert!(known("sample:dungeon"));
        assert!(!known("sample:other"));
    })
    .unwrap();
}
