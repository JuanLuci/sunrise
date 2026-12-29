//! `/clone` loads the source block entity's data and components into the placed block's own.
use sunrise_core::nbt::Tag;
use sunrise_level::containers::BlockEntity;

impl crate::game::ServerGame<'_> {
    /// The block entity `CloneCommands`' barrier takes away first: whether there was one.
    pub(in crate::game::server_side) fn clear_clone_destination(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        pos: [i32; 3],
    ) -> bool {
        let key = (pos[0], pos[1], pos[2]);
        if !lp.common.lv.world.block_entities.contains_key(&key) {
            return false;
        }
        self.drop_block_entity(lp, pos);
        lp.common.lv.world.invalidate_replaced_group(key);
        true
    }
    /// `loadCustomOnly`, then `setComponents`, on the block entity of the block now at `pos`.
    pub(in crate::game::server_side) fn load_clone_data(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        pos: [i32; 3],
        data: Option<Tag>,
        cleared: bool,
    ) {
        let key = (pos[0], pos[1], pos[2]);
        if (cleared || data.is_some()) && !lp.common.lv.world.block_entities.contains_key(&key) {
            let landed = lp.common.lv.world.block(pos[0], pos[1], pos[2]);
            if let Some(own) = self.new_block_entity_for_state(lp, landed) {
                lp.common.lv.world.replace_block_entity(key, own);
            }
        }
        let Some(data) = data else {
            return;
        };
        let components = data.get("components").cloned();
        self.load_block_entity_tag(lp, pos, data);
        let world = &mut lp.common.lv.world;
        // A mod's keeps its components in its own data.
        let kind = match world.block_entities.get(&key) {
            None | Some(BlockEntity::Mod(_)) => return,
            Some(own) => own.id().to_owned(),
        };
        if let Some(components) = components {
            let mut extras = world.block_entity_extras(key);
            let source = extras.source.get_or_insert_with(|| {
                Tag::compound([
                    ("id", Tag::String(kind.as_str().into())),
                    ("x", Tag::Int(pos[0])),
                    ("y", Tag::Int(pos[1])),
                    ("z", Tag::Int(pos[2])),
                ])
            });
            if let Tag::Compound(source) = source {
                source.insert("components".into(), components);
            }
            world.set_block_entity_extras(key, extras);
        }
    }
}

use sunrise_gameplay_common::game::native_hooks::SharedGameExt1 as _;
