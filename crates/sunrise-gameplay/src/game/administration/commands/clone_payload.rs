//! Snapshot what the level keeps beside clone's selected block entities.
use sunrise_core::nbt::Tag;
use sunrise_gameplay_common::game::block_items::BlockItemsGameExt1 as _;
use sunrise_gameplay_common::hoppers::HopperState;
use sunrise_level::containers::BlockEntity;
use sunrise_sim::save::PendingContainerLoot;

pub(in crate::game) struct CloneBlockPayload {
    entity: Option<BlockEntity>,
    name: Option<Tag>,
    pending: Option<PendingContainerLoot>,
    lock: Option<Tag>,
    components: Option<Tag>,
    hopper: Option<HopperState>,
}
impl crate::game::ServerGame<'_> {
    pub(in crate::game::server_side) fn clone_block_payload(
        &self,
        lp: &crate::game::server_side::ServerTurn,
        key: (i32, i32, i32),
    ) -> CloneBlockPayload {
        CloneBlockPayload {
            entity: lp.common.lv.world.block_entities.get(&key).cloned(),
            name: lp.common.lv.world.block_names.get(&key).cloned(),
            pending: lp.common.lv.world.block_entity_extras(key).pending_loot,
            lock: lp.common.lv.world.block_lock(key).cloned(),
            components: lp.common.lv.world.block_components(key).cloned(),
            // The clone is a new block entity: it has the cooldown, not the time of the last tick.
            hopper: (lp.lv.hoppers.get(&key))
                .map(|hopper| HopperState::with_cooldown(hopper.cooldown)),
        }
    }
    /// Replacements discard the previous marker before removal can access it.
    pub(in crate::game::server_side) fn discard_clone_loot(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        pos: [i32; 3],
    ) {
        sunrise_gameplay_common::game::container_loot_level::take_block_pending(
            &mut lp.common.lv.world,
            (pos[0], pos[1], pos[2]),
        );
    }
    pub(in crate::game::server_side) fn apply_clone_payload(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        pos: [i32; 3],
        payload: CloneBlockPayload,
    ) {
        let key = (pos[0], pos[1], pos[2]);
        if let Some(entity) = payload.entity {
            lp.common.lv.world.replace_block_entity(key, entity);
            match payload.name {
                Some(name) => lp.common.lv.world.block_names.insert(key, name),
                None => lp.common.lv.world.block_names.remove(&key),
            };
            lp.common.lv.world.with_chunk_extras(key, |extras| {
                extras.pending_loot.remove(&key);
                extras
                    .pending_loot
                    .extend(payload.pending.map(|pending| (key, pending)));
            });
            let world = &lp.common.lv.world;
            if payload.lock.is_some()
                || payload.components.is_some()
                || world.block_lock(key).is_some()
                || world.block_components(key).is_some()
            {
                let mut loaded = self.saved_block_entity(lp, key, false);
                if let Some(Tag::Compound(map)) = &mut loaded {
                    let kept = [("lock", payload.lock), ("components", payload.components)];
                    map.extend(kept.into_iter().filter_map(|(k, v)| Some((k.into(), v?))));
                }
                if let Some(loaded) = loaded {
                    lp.common.lv.world.set_block_lock(key, &loaded);
                    lp.common.lv.world.set_block_components(key, &loaded);
                }
            }
            match payload.hopper {
                Some(hopper) => lp.lv.hoppers.insert(key, hopper),
                None => lp.lv.hoppers.remove(&key),
            };
            self.notify_block_entity_load_additional(lp, key);
        }
    }
}

use sunrise_gameplay_common::game::native_hooks::block_entity_load_additional::BlockEntityLoadAdditionalGameExt1 as _;
