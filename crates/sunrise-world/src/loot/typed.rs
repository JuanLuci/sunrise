//! A loot value typed in a command, beside the NBT it was read from: its JSON alone loses `5s`, `1b` and `[I;1]`.
use serde_json::Value;
use std::cell::OnceCell;
use sunrise_core::fast_hash::FxHashMap;
use sunrise_core::nbt::Tag;

/// Finds the NBT of any value inside `root` by that value's address; the table is built on the first question.
pub(super) struct TypedSource<'a> {
    root: (&'a Value, &'a Tag),
    by_value: OnceCell<FxHashMap<*const Value, &'a Tag>>, // LOOKUP
}

impl<'a> TypedSource<'a> {
    pub(super) fn new(root: &'a Value, nbt: &'a Tag) -> Self {
        Self {
            root: (root, nbt),
            by_value: OnceCell::new(),
        }
    }

    /// The NBT `value` was converted from, or `None` for a value that is not inside the root.
    pub(super) fn find(&self, value: &Value) -> Option<&'a Tag> {
        self.by_value
            .get_or_init(|| {
                let mut found = FxHashMap::default(); // LOOKUP
                collect(self.root.0, self.root.1, &mut found);
                found
            })
            .get(&std::ptr::from_ref(value))
            .copied()
    }
}

fn collect<'a>(value: &'a Value, tag: &'a Tag, found: &mut FxHashMap<*const Value, &'a Tag>) {
    found.insert(std::ptr::from_ref(value), tag);
    match (value, tag) {
        (Value::Object(fields), Tag::Compound(compound)) => {
            for (key, tag) in compound.iter() {
                if let Some(value) = fields.get(&key.to_string_lossy()) {
                    collect(value, tag, found);
                }
            }
        }
        (Value::Array(values), Tag::List(tags)) => {
            for (value, tag) in values.iter().zip(tags) {
                collect(value, tag, found);
            }
        }
        _ => {}
    }
}

/// `value` with each compound the game keeps as NBT (`nbt`, `custom_data`, `entity_data` and the like) as SNBT text, which its
/// codec reads like the compound and which keeps every number's type.
pub fn with_nbt_text(value: &Value, tag: &Tag) -> Value {
    match (value, tag) {
        (Value::Object(fields), Tag::Compound(compound)) => {
            let mut out = fields.clone();
            for (key, tag) in compound.iter() {
                let key = key.to_string_lossy();
                let Some(value) = out.get_mut(&key) else {
                    continue;
                };
                let id = key.strip_prefix("minecraft:").unwrap_or(&key);
                *value = if id == "nbt" || crate::custom_data::reads_text(id) {
                    nbt_text(value, tag)
                } else {
                    with_nbt_text(value, tag)
                };
            }
            Value::Object(out)
        }
        (Value::Array(values), Tag::List(tags)) => values
            .iter()
            .zip(tags)
            .map(|(value, tag)| with_nbt_text(value, tag))
            .collect(),
        _ => value.clone(),
    }
}

/// A compound as SNBT text; anything else as it is.
pub(super) fn nbt_text(value: &Value, tag: &Tag) -> Value {
    match tag {
        Tag::Compound(_) => Value::String(crate::snbt_text::to_snbt(tag)),
        _ => value.clone(),
    }
}

#[cfg(test)]
#[path = "typed_tests.rs"]
mod tests;
