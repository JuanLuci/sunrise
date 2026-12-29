//! An end crystal's construction and the blocks its tick reads.
use sunrise_core::position::BlockPos;
use sunrise_gameplay_common::game::GameGameExt1 as _;
use sunrise_gameplay_common::game::dragon_common::Crystal;
use sunrise_sim::store::key::EntityKey;
use sunrise_world::entity_move::MovementRecord;

impl crate::game::ServerGame<'_> {
    /// Whether the crystal `key` is in a portal block, which it goes through before it lights its fire.
    pub(in crate::game::server_side) fn crystal_meets_portal(
        &self,
        lp: &mut crate::game::server_side::ServerTurn,
        key: EntityKey,
    ) -> bool {
        let Some(crystal) = lp.common.lv.bodies.crystals.get(key) else {
            return false;
        };
        let stay = MovementRecord::straight(crystal.previous, crystal.position);
        let [width, height, _] = Crystal::DIMENSIONS;
        let mut portal_sections = std::mem::take(&mut lp.common.lv.portal_sections);
        let met = self.swept_portals(lp, &[stay], (width, height), true, &mut portal_sections);
        lp.common.lv.portal_sections = portal_sections;
        !met.is_empty()
    }
    /// The fire a crystal's tick lights in the air of the block it is in.
    pub(in crate::game::server_side) fn light_crystal(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        at: [i32; 3],
    ) {
        let world = &lp.common.lv.world;
        if self
            .common
            .res
            .facts()
            .is_air(world.block(at[0], at[1], at[2]))
            && world.loaded(at[0], at[2])
            && let Some(fire) = self
                .common
                .pack
                .assets
                .registry
                .default_state("minecraft:fire")
        {
            let _ = self.level_set(lp, at, fire);
        }
    }
    /// The fire of the crystals that met a portal this tick: at the exit for one that came out in this level, where it
    /// left from for one that changed level. One that waits for its exit to load is on its way and lights none.
    pub(in crate::game::server_side) fn light_travelled_crystals(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
    ) {
        for (key, left) in std::mem::take(&mut lp.lv.portal_states.crystal_fires) {
            let crystal = lp.common.lv.bodies.crystals.get(key);
            let waits = crystal.is_some_and(|c| {
                let mut waiting = lp.lv.portal_states.gateway_arrivals.iter();
                waiting.any(|arrival| arrival.traveller == c.id)
            });
            let at = crystal.map_or(left, |c| {
                let at = BlockPos::containing(c.position);
                [at.x, at.y, at.z]
            });
            if !waits {
                self.light_crystal(lp, at);
            }
        }
    }
    /// `EndCrystal.tick`'s `applyEffectsFromBlocks` for the crystal `key`, which never moves: a cobweb or powder snow in its box (2 x 2 x 2, deflated by `1.0E-5F`) calls `makeStuckInBlock`, which resets its fall distance. Powder snow's inside shape for a fall over 2.5 is only 0.9 tall (`FALLING_COLLISION_SHAPE`). A bubble column's reset and `stepOn` for a grounded crystal are not ported.
    pub(in crate::game::server_side) fn crystal_block_effects(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        key: EntityKey,
    ) {
        let Some((p, fall)) = lp
            .common
            .lv
            .bodies
            .crystals
            .get(key)
            .map(|c| (c.position, c.fall.1))
        else {
            return;
        };
        let e = f64::from(1.0e-5_f32);
        let lo = [p.x - 1.0 + e, p.y + e, p.z - 1.0 + e].map(|v| v.floor() as i32);
        let hi = [p.x + 1.0 - e, p.y + 2.0 - e, p.z + 1.0 - e].map(|v| v.floor() as i32);
        let facts = self.common.res.facts();
        let stuck = (lo[0]..=hi[0]).any(|x| {
            (lo[1]..=hi[1]).any(|y| {
                (lo[2]..=hi[2]).any(
                    |z| match &*facts.get(lp.common.lv.world.block(x, y, z)).name {
                        "minecraft:cobweb" => true,
                        "minecraft:powder_snow" => fall <= 2.5 || p.y + e < f64::from(y) + 0.9,
                        _ => false,
                    },
                )
            })
        });
        if stuck && let Some(c) = lp.common.lv.bodies.crystals.get_mut(key) {
            c.fall.1 = 0.0;
        }
    }
}
