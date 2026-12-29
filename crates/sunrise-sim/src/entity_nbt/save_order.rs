//! The order vanilla writes an entity's fields in. `CompoundTag` is a Java hash map: where two keys
//! share a bucket, the one written first is listed first.
use sunrise_core::nbt::{Compound, Tag};

/// The fields of every entity, then those of a living one, then those of a mob.
const FIRST: [&str; 48] = [
    // A rider's.
    "id",
    "Pos",
    "Motion",
    "Rotation",
    "fall_distance",
    "Fire",
    "Air",
    "OnGround",
    "Invulnerable",
    "PortalCooldown",
    "invulnerable_time",
    "UUID",
    "CustomName",
    "CustomNameVisible",
    "Silent",
    "NoGravity",
    "Glowing",
    "TicksFrozen",
    "HasVisualFire",
    "Tags",
    "data",
    "Health",
    "HurtTime",
    "DeathTime",
    "AbsorptionAmount",
    "current_impulse_context_reset_grace_time",
    "current_explosion_impact_pos",
    "attributes",
    "active_effects",
    "FallFlying",
    "sleeping_pos",
    "Brain",
    "last_hurt_by_player",
    "last_hurt_by_player_memory_time",
    "last_hurt_by_mob",
    "ticks_since_last_hurt_by_mob",
    "equipment",
    "locator_bar_icon",
    "CanPickUpLoot",
    "PersistenceRequired",
    "drop_chances",
    "leash",
    "home_radius",
    "home_pos",
    "LeftHanded",
    "DeathLootTable",
    "DeathLootTableSeed",
    "NoAI",
];

/// The entity's fields, written again in that order, and its riders'; those of its own type keep
/// theirs.
pub fn in_save_order(tag: Tag) -> Tag {
    let Tag::Compound(mut fields) = tag else {
        return tag;
    };
    let mut ordered = Compound::new();
    for name in FIRST {
        if let Some(value) = fields.remove_str(name) {
            ordered.insert(name.into(), value);
        }
    }
    let riders = fields.remove_str("Passengers");
    for (name, value) in fields {
        ordered.insert(name, value);
    }
    if let Some(mut riders) = riders {
        if let Tag::List(riders) = &mut riders {
            for rider in riders {
                *rider = in_save_order(std::mem::replace(rider, Tag::Byte(0)));
            }
        }
        ordered.insert("Passengers".into(), riders);
    }
    Tag::Compound(ordered)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A sleeper's field is written before its brain, not with those of its type.
    #[test]
    fn where_a_living_entity_sleeps_is_listed_before_its_brain() {
        let names = ["Brain", "Age", "sleeping_pos", "FallFlying"];
        let fields = names.map(|name| (name, Tag::Int(1)));
        let Tag::Compound(ordered) = in_save_order(Tag::compound(fields)) else {
            panic!("no compound")
        };
        let names: Vec<_> = ordered.keys().map(|name| name.to_string_lossy()).collect();
        // The two share a bucket; the others don't.
        assert_eq!(names, ["sleeping_pos", "Brain", "FallFlying", "Age"]);
    }

    #[test]
    fn a_field_of_every_entity_is_listed_before_one_of_its_type() {
        let mut fields = Compound::new();
        // `Age` and `Tags` share a bucket.
        for name in ["Age", "Tags", "Pos"] {
            fields.insert(name.into(), Tag::Int(1));
        }
        let rider = Tag::Compound(fields.clone());
        fields.insert("Passengers".into(), Tag::List(vec![rider]));
        let check = |tag: &Tag, count: usize| {
            let Tag::Compound(ordered) = tag else {
                panic!("no compound")
            };
            let names: Vec<_> = ordered.keys().map(|name| name.to_string_lossy()).collect();
            let at = |name: &str| names.iter().position(|other| other == name).unwrap();
            assert!(at("Tags") < at("Age"), "{names:?}");
            assert_eq!(names.len(), count);
        };
        let ordered = in_save_order(Tag::Compound(fields));
        check(&ordered, 4);
        let Some(Tag::List(riders)) = ordered.get("Passengers") else {
            panic!("no riders")
        };
        check(&riders[0], 3);
    }
}
