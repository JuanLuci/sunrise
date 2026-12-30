//! Block callbacks shared by thrown projectiles, tridents and fishing bobbers.
use sunrise_core::{geometry::Vec3, position::BlockPos};
use sunrise_game_data::Result;
use sunrise_gameplay_common::game::creatures::ProjectileHitter;
use sunrise_sim::mobs::Who;

impl crate::game::ServerGame<'_> {
    /// The common block-state callbacks before projectile-specific breaking.
    pub(in crate::game) fn projectile_block_impact(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        projectile: &ProjectileHitter,
        pos: [i32; 3],
        at: Vec3,
        face: [i32; 3],
    ) -> Result<()> {
        self.bell_projectile_hit(lp, projectile, pos, at, face);
        self.amethyst_projectile_hit(lp, pos);
        if self.with_level(lp, |blocks, level, ticks| {
            blocks.big_dripleaf_projectile_hit(level, ticks, BlockPos::new(pos[0], pos[1], pos[2]))
        }) {
            self.server_process_level_events(lp)?;
        }
        Ok(())
    }

    /// `TargetBlock.onProjectileHit`: a target block takes its power from
    /// where the projectile landed and resets after 20 ticks for an arrow, 8
    /// for any other projectile. A player's shot counts as a target hit.
    pub(in crate::game) fn target_block_hit(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        p: &ProjectileHitter,
        pos: [i32; 3],
        at: Vec3,
        face: [i32; 3],
    ) {
        let block = BlockPos::new(pos[0], pos[1], pos[2]);
        let arrow = p.arrow;
        let location = [at.x, at.y, at.z];
        let hit = self.with_level(lp, |b, level, ticks| {
            b.target_projectile_hit(level, ticks, block, location, face, arrow)
        });
        if let Some(strength) = hit {
            let _ = self.server_process_level_events(lp);
            self.native_target_hit(lp, lp.common.lv.dim().id(), pos, strength);
            self.as_projectile_owner(lp, p, |g, lp| {
                g.award_custom_stat(lp, "target_hit", 1);
                let projectile = sunrise_sim::advancements::EntityView {
                    kind: p.kind.to_owned(),
                    position: [p.position.x, p.position.y, p.position.z],
                    ..Default::default()
                };
                g.trigger_target_hit(lp, &projectile, strength);
            });
        }
    }

    /// Runs `credit` as the player who owns `p`, whoever's turn this is, and
    /// not at all for another owner or a player who has left.
    pub(in crate::game) fn as_projectile_owner(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        p: &ProjectileHitter,
        credit: impl FnOnce(&mut Self, &mut crate::game::server_side::ServerTurn),
    ) {
        if p.owner != Some(Who::Player) {
            return;
        }
        match p
            .guest
            .filter(|conn| self.server.players.actor_conn() != Some(*conn))
        {
            Some(conn) => {
                self.as_player(lp, conn, credit);
            }
            None => credit(self, lp),
        }
    }
}

use sunrise_gameplay_common::game::GameGameExt1 as _;
