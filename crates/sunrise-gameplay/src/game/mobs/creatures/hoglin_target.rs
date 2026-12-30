//! Apply a hoglin broadcast after its vanilla target selection and mod approval, and the
//! throw of a headbutt that landed.
use super::{Vec3, Who};
use crate::game::native_mob_refs;

impl crate::game::ServerGame<'_> {
    /// `HoglinBase.throwTarget`, with the target's own knockback resistance.
    pub(in crate::game) fn hoglin_throw(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        target: Who,
        from: Vec3,
        knockback: f64,
    ) {
        let (at, resistance) = match target {
            Who::Player => {
                let Some(p) = lp.common.pl.player.as_mut() else {
                    return;
                };
                let resistance = p.attribute("minecraft:knockback_resistance");
                (p.position, resistance.unwrap_or(0.0))
            }
            Who::Mob(id) => {
                let Some((_, m, base)) = self.mob_and_base(lp, id) else {
                    return;
                };
                (base.position(), m.knockback_resistance())
            }
        };
        let Some(push) = sunrise_sim::mobs::piglin::throw_velocity(
            from,
            at,
            knockback - resistance,
            lp.common.lv.world.random.get_mut(),
        ) else {
            return;
        };
        let push = Vec3::new(push[0], push[1], push[2]);
        match target {
            Who::Player => {
                if let Some(p) = lp.common.pl.player.as_mut() {
                    p.velocity = p.velocity.add_vector(push);
                }
            }
            Who::Mob(id) => {
                if let Some(key) = self.mob_key_by_id(lp, id) {
                    self.edit_mob_velocity(lp, key, |v| v.add_vector(push));
                }
            }
        }
    }

    pub(in crate::game) fn hoglin_attack_target(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        mob: u32,
        target: Who,
        player: Option<u32>,
    ) {
        let current_player = self
            .mob_key_by_id(lp, mob)
            .and_then(|key| lp.common.lv.bodies.living(key)?.selected)
            .and_then(|incarnation| {
                self.server
                    .lan
                    .as_ref()?
                    .hub
                    .guests
                    .by_incarnation(incarnation)
            })
            .map(|guest| guest.conn);
        let position = |who: Who, current: bool| match who {
            Who::Mob(id) => {
                let key = native_mob_refs::mob_key(lp, id)?;
                let r = sunrise_sim::mobs::mob_read(
                    &lp.common.lv.bodies.mobs,
                    &lp.common.lv.store,
                    key,
                )?;
                r.synced.alive().then(|| r.base.position())
            }
            Who::Player => {
                let connection = if current { current_player } else { player };
                let id = mod_api::EntityId::new(
                    u32::try_from(self.player_entity_id_by_connection(lp, connection)?).ok()?,
                )?;
                let epoch = self.common.native_lifecycle.epoch()?;
                let p = self.entity_position(
                    lp,
                    mod_api::EntityRef::new(epoch, id, mod_api::Incarnation::ENTITY),
                )?;
                Some(Vec3::new(p[0], p[1], p[2]))
            }
        };
        let proposal = self.mob_and_base(lp, mob).and_then(|(_, m, base)| {
            sunrise_sim::mobs::piglin::receive_attack_target(m, base, target, position)
        });
        if let Some(target) = proposal {
            self.set_event_ai_target(lp, mob, Some(target), player);
        }
    }
}

use sunrise_gameplay_common::game::native_entity_refs_common::NativeEntityRefsCommonGameExt1 as _;
