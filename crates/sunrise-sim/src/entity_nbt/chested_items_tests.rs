use super::*;
use crate::mobs::Species;

/// `AbstractChestedHorse.addAdditionalSaveData`: `Items` is there whenever the animal has a chest.
#[test]
fn an_empty_chest_still_saves_its_list() {
    for (name, species, chest) in [
        ("donkey", Species::Donkey, true),
        ("mule", Species::Mule, true),
        ("llama", Species::Llama, true),
        ("trader_llama", Species::TraderLlama, true),
        ("donkey", Species::Donkey, false),
        ("horse", Species::Horse, false),
    ] {
        let mut kind = crate::mobs::sensor_scan_tests::kind();
        let def = Arc::make_mut(&mut kind);
        def.id = format!("minecraft:{name}");
        def.species = species;
        let types = [(def.id.clone(), kind)].into();
        let raw = Tag::compound([
            ("id", string(&format!("minecraft:{name}"))),
            ("Pos", doubles(&[1.5, 200.0, 1.5])),
            ("ChestedHorse", Tag::Byte(i8::from(chest))),
        ]);
        let (base, mob, synced) = mob_from_nbt(&raw, &types, 7, None).unwrap();
        for source in [None, Some(&raw)] {
            let saved = mob_to_nbt(
                &mob,
                &base,
                synced.read(),
                source,
                None,
                |_| None,
                &Default::default(),
            );
            let expected = chest.then(|| Tag::List(vec![]));
            assert_eq!(saved.get("Items"), expected.as_ref(), "{name}, {chest}");
        }
    }
}
