//! Goats (`Goat`, `GoatAi`): the lowered head (`lowerHeadTick`, entity
//! events 58 and 59) and the behaviours only a goat's brain has. The ram:
//! `PrepareRamNearestTarget` picks the nearest living thing it can see, walks
//! to a spot four to seven blocks away in a straight line and waits there 20
//! ticks with its head down; `RamTarget` then charges at it, knocks it back,
//! or breaks a horn on a log, stone or ore. The long jump:
//! `LongJumpToRandomPos` picks a spot it cannot walk to, faces it for 40 ticks
//! and leaps; `LongJumpMidJump` holds the pose until it lands. The rest of the
//! brain is in animal_brain.rs.
use super::{
    Damage, DamageKind, EntityBase, Mob, MobEvent, MobSyncedRef, MobSyncedWork, MobWorld, Who,
    animal_brain::{self, Bx, Tracker, WalkTarget, find_closest, mem, mem_ref},
    brain::Timed,
    frog, sync,
};
use crate::store::base::BaseFlags;
use mod_api::SoundSource;
use sunrise_core::{geometry::Vec3, random::RandomSource};

/// `GoatAi.TIME_BETWEEN_RAMS` and `TIME_BETWEEN_RAMS_SCREAMER`.
const RAMS: (i32, i32) = (600, 6000);
const RAMS_SCREAMER: (i32, i32) = (100, 300);
const RAM_PREPARE_TIME: i64 = 20;
const MIN_RAM_DISTANCE: i32 = 4;
const MAX_RAM_DISTANCE: i32 = 7;
/// `PrepareRamNearestTarget.TIME_OUT_DURATION` and `RamTarget`'s.
const PREPARE_TIME_OUT: i32 = 160;
const RAM_TIME_OUT: i32 = 200;
/// `GoatAi.TIME_BETWEEN_LONG_JUMPS`, `MAX_LONG_JUMP_WIDTH` and
/// `MAX_LONG_JUMP_HEIGHT`.
const LONG_JUMPS: (i32, i32) = (600, 1200);
const JUMP_WIDTH: i32 = 5;
const JUMP_HEIGHT: i32 = 5;
/// `LongJumpToRandomPos.FIND_JUMP_TRIES`, `PREPARE_JUMP_DURATION` and its
/// timeout, and `LongJumpMidJump.TIME_OUT_DURATION`.
const FIND_JUMP_TRIES: i32 = 20;
const PREPARE_JUMP_DURATION: i64 = 40;
const JUMP_TIME_OUT: i32 = 200;
const MID_JUMP_TIME_OUT: i32 = 100;

#[derive(Clone, Copy, Debug)]
pub(super) struct Candidate {
    start: [i32; 3],
    target_pos: [i32; 3],
    target: Who,
}

/// The lowered head. `RAM_COOLDOWN_TICKS` and `LONG_JUMP_COOLDOWN_TICKS` are
/// brain memories kept with `finalizeSpawn`'s, saved with the others.
#[derive(Clone, Debug, Default)]
pub struct State {
    lower_head_tick: i32,
    lowering_head: bool,
    /// `LivingEntity.discardFriction`, set through the long jump.
    pub discard_friction: bool,
}

/// `Goat.handleEntityEvent`: 58 lowers the head, 59 raises it.
pub fn entity_event(m: &mut Mob, event: u8) {
    match event {
        58 => m.extra.goat.lowering_head = true,
        59 => m.extra.goat.lowering_head = false,
        _ => {}
    }
}
/// `Entity.setPose` and the `refreshDimensions` it triggers, for a goat of a
/// server: the pose's box (`Goat.getDefaultDimensions` scales a long jump's
/// by 0.7), and a box that grew (the goat lands) is moved to a free spot
/// (`fudgePositionAfterSizeChange`).
pub fn set_pose(m: &mut Mob, base: &mut EntityBase, w: &MobWorld, id: u8) {
    let (old_w, old_h, _) = m.dims();
    m.extra.pose = id;
    m.fudge_position_after_size_change(base, w, old_w, old_h);
}
/// `Goat.aiStep`'s `lowerHeadTick`; a client runs it too.
pub fn tick(m: &mut Mob) {
    let g = &mut m.extra.goat;
    g.lower_head_tick += if g.lowering_head { 1 } else { -2 };
    g.lower_head_tick = g.lower_head_tick.clamp(0, 20);
}
/// `RAM_COOLDOWN_TICKS`.
pub fn ram_cooldown(m: &Mob) -> Option<i32> {
    m.extra
        .memories
        .iter()
        .find(|x| x.0 == RAM_COOLDOWN)
        .map(|x| x.1 as i32)
}
pub fn set_ram_cooldown(m: &mut Mob, ticks: Option<i32>) {
    let memories = &mut m.extra.memories;
    let at = memories.iter().position(|x| x.0 == RAM_COOLDOWN);
    match (at, ticks) {
        (Some(i), Some(t)) => memories[i] = (RAM_COOLDOWN, i64::from(t), i64::MAX),
        (Some(i), None) => {
            memories.remove(i);
        }
        (None, Some(t)) => memories.push((RAM_COOLDOWN, i64::from(t), i64::MAX)),
        (None, None) => {}
    }
}
const RAM_COOLDOWN: &str = "ram_cooldown_ticks";
/// `Goat.getRammingXHeadRot`.
pub fn ramming_x_head_rot(m: &Mob) -> f32 {
    let max = if m.is_baby() { 52.5_f32 } else { 30.0 };
    m.extra.goat.lower_head_tick as f32 / 20.0 * max * (std::f32::consts::PI / 180.0)
}
/// A server's `level.broadcastEntityEvent(goat, 58 or 59)`.
fn lower_head(m: &mut Mob, base: &EntityBase, events: &mut Vec<MobEvent>, lower: bool) {
    let event: i8 = if lower { 58 } else { 59 };
    entity_event(m, event as u8);
    events.push(MobEvent::EntityEvent {
        mob: base.id.get(),
        event,
        at: base.position().components(),
    });
}
/// `UniformInt.sample` of the level's random.
fn sample(cx: &mut Bx, (min, max): (i32, i32)) -> i32 {
    cx.level.random().map_or(min, |r| {
        r.next_int_between_inclusive(min, max).unwrap_or(min)
    })
}
/// `Goat.isScreamingGoat`.
fn screaming(synced: MobSyncedRef<'_>) -> bool {
    synced
        .species()
        .and_then(|s| s.screaming())
        .unwrap_or(false)
}
/// `Goat.hasLeftHorn` and `hasRightHorn`; a goat starts with both.
fn horns(synced: MobSyncedRef<'_>) -> [bool; 2] {
    synced
        .species()
        .and_then(|s| s.horns())
        .unwrap_or([true; 2])
}
fn rams(synced: MobSyncedRef<'_>) -> (i32, i32) {
    if screaming(synced) {
        RAMS_SCREAMER
    } else {
        RAMS
    }
}
fn block_of(p: Vec3) -> [i32; 3] {
    [p.x.floor() as i32, p.y.floor() as i32, p.z.floor() as i32]
}
fn play(base: &EntityBase, events: &mut Vec<MobEvent>, sound: &'static str, pitch: f32) {
    // PrepareRamNearestTarget / RamTarget use the level overload even when
    // Silent is set; the receiving client's bound instance checks silence.
    events.push(MobEvent::bound_sound(
        base,
        sound,
        SoundSource::Neutral,
        1.0,
        pitch,
    ));
}

/// `PrepareRamNearestTarget.isWalkableBlock`.
fn walkable(m: &Mob, w: &MobWorld, p: [i32; 3]) -> bool {
    m.stable_destination(w, p) && m.malus(w.path_type_static(p[0], p[1], p[2])) == 0.0
}
/// `PrepareRamNearestTarget.calculateRammingStartPosition`.
fn ramming_start(
    m: &mut Mob,
    base: &EntityBase,
    synced: MobSyncedRef<'_>,
    w: &MobWorld,
    target: [i32; 3],
) -> Option<[i32; 3]> {
    if !walkable(m, w, target) {
        return None;
    }
    // Direction.Plane.HORIZONTAL: north, east, south, west.
    let mut starts = Vec::new();
    for (dx, dz) in [(0, -1), (1, 0), (0, 1), (-1, 0)] {
        let mut p = target;
        for _ in 0..MAX_RAM_DISTANCE {
            p = [p[0] + dx, p[1], p[2] + dz];
            if !walkable(m, w, p) {
                p = [p[0] - dx, p[1], p[2] - dz];
                break;
            }
        }
        let manhattan =
            (p[0] - target[0]).abs() + (p[1] - target[1]).abs() + (p[2] - target[2]).abs();
        if manhattan >= MIN_RAM_DISTANCE {
            starts.push(p);
        }
    }
    let here = block_of(base.position());
    let sqr = |p: &[i32; 3]| {
        (0..3)
            .map(|i| i64::from(p[i] - here[i]).pow(2))
            .sum::<i64>()
    };
    starts.sort_by_key(sqr);
    starts.into_iter().find(|&p| {
        m.create_path_to(base, synced, w, p, 0)
            .is_some_and(|path| path.reached)
    })
}
/// `PrepareRamNearestTarget.chooseRamPosition`.
fn choose(m: &mut Mob, cx: &mut Bx, target: Who) -> Option<Candidate> {
    let target_pos = block_of(cx.w.target_info(target)?.position);
    let start = ramming_start(m, cx.base, cx.synced.read(), cx.w, target_pos)?;
    Some(Candidate {
        start,
        target_pos,
        target,
    })
}
/// `GoatAi.RAM_TARGET_CONDITIONS`, a combat test with no range: anything but a
/// goat, inside the world border, that can be attacked, is no ally and is in
/// sight.
fn may_ram(m: &mut Mob, base: &EntityBase, w: &MobWorld, who: Who) -> bool {
    let id = base.id.get();
    let bounds = match who {
        Who::Player => {
            let Some(p) = w.selected_player() else {
                return false;
            };
            let allied = w
                .selected_player_identity()
                .is_some_and(|(_, pid)| w.teams.player_allied(id, pid));
            if !p.alive || p.creative || p.spectator || w.difficulty.id == 0 || allied {
                return false;
            }
            p.bounds
        }
        Who::Mob(other) => {
            let Some(s) = w.seen(other) else { return false };
            if other == id
                || !s.alive
                || s.species == super::Species::Goat
                || !s.seen_as_enemy()
                || crate::scoreboard::teams_allied(w.teams.of(Who::Mob(id)), w.teams.of(who))
            {
                return false;
            }
            s.bounds
        }
    };
    let inside = w.border.is_none_or(|border| {
        let (lo, hi) = (bounds.min_position(), bounds.max_position());
        border.is_within_bounds(lo.x, lo.z, 0.0)
            && border.is_within_bounds(hi.x - 1.0e-5, hi.z - 1.0e-5, 0.0)
    });
    inside && m.sees(base, w, who)
}
/// `PrepareRamNearestTarget.tick`.
fn prepare_tick(
    m: &mut Mob,
    cx: &mut Bx,
    candidate: &mut Option<Candidate>,
    reached_at: &mut Option<i64>,
) {
    let Some(c) = *candidate else { return };
    let Some(t) = cx.w.target_info(c.target) else {
        return;
    };
    let mm = mem(m);
    mm.walk_target.set(WalkTarget {
        target: Tracker::Block(c.start),
        speed: 1.25,
        close: 0,
    });
    mm.look_target.set(Tracker::entity(c.target, true));
    if block_of(t.position) != c.target_pos {
        // The target moved: the head comes up and a new spot is chosen.
        lower_head(m, cx.base, cx.events, false);
        m.nav_stop();
        *reached_at = None;
        *candidate = choose(m, cx, c.target);
    } else if block_of(cx.base.position()) == c.start {
        lower_head(m, cx.base, cx.events, true);
        let since = *reached_at.get_or_insert(cx.now);
        if cx.now - since >= RAM_PREPARE_TIME {
            // getEdgeOfBlock.
            let edge = |i: usize| {
                f64::from(c.target_pos[i])
                    + 0.5
                    + 0.5 * f64::from((c.target_pos[i] - c.start[i]).signum())
            };
            mem(m)
                .ram_target
                .set(Vec3::new(edge(0), f64::from(c.target_pos[1]), edge(2)));
            let sound = if screaming(cx.synced.read()) {
                "entity.goat.screaming.prepare_ram"
            } else {
                "entity.goat.prepare_ram"
            };
            let pitch = m.voice_pitch();
            play(cx.base, cx.events, sound, pitch);
            *candidate = None;
        }
    }
}
/// `RamTarget.tick`, charging along `direction`.
fn ram_tick(m: &mut Mob, cx: &mut Bx, direction: Vec3) {
    let impact = if screaming(cx.synced.read()) {
        "entity.goat.screaming.ram_impact"
    } else {
        "entity.goat.ram_impact"
    };
    let from = cx.base.position().components();
    let self_id = cx.base.id.get();
    if let Some(target) = rammed(m, cx.base, cx.w) {
        // hurtServer by `noAggroMobAttack`, then the knockback.
        let amount = m.attrs.attack_damage;
        match target {
            Who::Player => cx
                .events
                .push(cx.w.route_player_event(MobEvent::DamagePlayer {
                    amount,
                    from,
                    kind: "minecraft:mob_attack_no_aggro",
                    wielder: None,
                })),
            Who::Mob(id) => cx.events.push(MobEvent::AttackMob {
                target: id,
                amount,
                remember_target: false,
                // The same `noAggroMobAttack`: a ram angers no mob.
                source: Damage {
                    direct: None,
                    kind: DamageKind::MobAttackNoAggro,
                    ..Damage::mob(self_id, from)
                },
            }),
        }
        let level = |effect: &str| {
            m.extra
                .effects
                .iter()
                .find(|e| e.id == effect)
                .map_or(0, |e| e.amplifier + 1)
        };
        let boost = 0.25 * (level("minecraft:speed") - level("minecraft:slowness")) as f32;
        let factor = (m.ai.speed * 1.65).clamp(0.2, 3.0) + boost;
        // `blockingFactor * speedFactor` stays a float, then the force (a
        // double) scales it.
        let force = if m.is_baby() { 1.0 } else { 2.5 };
        let power = f64::from(factor) * force;
        // The knockback's source is `mobAttack`, not the hurt's `noAggroMobAttack`.
        let event = MobEvent::Knockback {
            target,
            power,
            x: direction.x,
            z: direction.z,
            source: Damage::mob(self_id, from),
            apply_blocking: Some(amount),
        };
        cx.events.push(if target == Who::Player {
            cx.w.route_player_event(event)
        } else {
            event
        });
        finish_ram(m, cx);
        play(cx.base, cx.events, impact, 1.0);
    } else if rammed_horn_block(m, cx.base, cx.w) {
        play(cx.base, cx.events, impact, 1.0);
        if drop_horn(m, cx.base, cx.synced, cx.events) {
            play(cx.base, cx.events, "entity.goat.horn_break", 1.0);
        }
        finish_ram(m, cx);
    } else if !mem(m).walk_target.present() || !mem(m).ram_target.present() {
        // The walk target is gone: the charge ended where it could. (The walk
        // target's block centre is never within a quarter block of the ram
        // target, a point on a block's floor.)
        finish_ram(m, cx);
    }
}
/// The first living thing in the goat's box that `RAM_TARGET_CONDITIONS`
/// allow.
fn rammed(m: &mut Mob, base: &EntityBase, w: &MobWorld) -> Option<Who> {
    let bounds = m.bounds(base);
    if w.selected_player()
        .is_some_and(|p| p.bounds.intersects(bounds))
        && may_ram(m, base, w, Who::Player)
    {
        return Some(Who::Player);
    }
    w.others_near(bounds)
        .filter(|s| s.bounds.intersects(bounds))
        .map(|s| Who::Mob(s.id))
        .find(|&who| may_ram(m, base, w, who))
}
/// `RamTarget.hasRammedHornBreakingBlock`: the block one step ahead, or the
/// one above it, snaps a horn.
fn rammed_horn_block(_m: &Mob, base: &EntityBase, w: &MobWorld) -> bool {
    let ahead = Vec3::new(base.velocity.x, 0.0, base.velocity.z).normalize();
    let at = block_of(base.position().add_vector(ahead));
    let snaps =
        |p: [i32; 3]| w.has_tag("minecraft:snaps_goat_horn", w.block_name(p[0], p[1], p[2]));
    snaps(at) || snaps([at[0], at[1] + 1, at[2]])
}
/// `Goat.dropHorn`: one of the horns it still has comes off and drops.
fn drop_horn(
    m: &mut Mob,
    base: &EntityBase,
    synced: &mut MobSyncedWork,
    events: &mut Vec<MobEvent>,
) -> bool {
    if m.is_baby() {
        return false;
    }
    let mut kept = horns(synced.read());
    let [left_lost, right_lost] = kept.map(|has| !has);
    if left_lost && right_lost {
        return false;
    }
    let lose_left = if left_lost {
        false
    } else if right_lost {
        true
    } else {
        m.random.next_boolean()
    };
    kept[usize::from(!lose_left)] = false;
    if let Some(slots) = synced.species_mut() {
        slots.set_horns(kept);
    }
    // `Mth.randomBetween(this.random, ..)` for the push, drawn after createHorn.
    let mut between = |min: f32, max: f32| f64::from(m.random.next_float() * (max - min) + min);
    let motion = [between(-0.2, 0.2), between(0.3, 0.7), between(-0.2, 0.2)];
    events.push(MobEvent::DropGoatHorn {
        mob: base.id.get(),
        screaming: screaming(synced.read()),
        at: base.position().components(),
        motion,
    });
    true
}
/// `Goat.createHorn`: the instrument is a random pick (by a random seeded
/// with the goat's UUID hash) from `#regular_goat_horns` or, for a screaming
/// goat, `#screaming_goat_horns`.
pub fn create_horn(uuid: [i32; 4], screaming: bool) -> &'static str {
    const REGULAR: [&str; 4] = [
        "minecraft:ponder_goat_horn",
        "minecraft:sing_goat_horn",
        "minecraft:seek_goat_horn",
        "minecraft:feel_goat_horn",
    ];
    const SCREAMING: [&str; 4] = [
        "minecraft:admire_goat_horn",
        "minecraft:call_goat_horn",
        "minecraft:yearn_goat_horn",
        "minecraft:dream_goat_horn",
    ];
    // The UUID's Java hash code: the two halves xored, then folded to an int.
    let [a, b, c, d] = uuid;
    let mut random = sunrise_core::random::LegacyRandom::new(i64::from(a ^ b ^ c ^ d));
    let list = if screaming { SCREAMING } else { REGULAR };
    list[random.next_int_bound(list.len() as i32).unwrap_or(0) as usize]
}
/// `RamTarget.finishRam`.
fn finish_ram(m: &mut Mob, cx: &mut Bx) {
    lower_head(m, cx.base, cx.events, false);
    let between = rams(cx.synced.read());
    let wait = sample(cx, between);
    set_ram_cooldown(m, Some(wait));
    mem(m).ram_target.clear();
}

/// The behaviours only `GoatAi` has.
#[derive(Clone, Debug)]
pub(super) enum Behavior {
    /// `CountDownCooldownTicks(LONG_JUMP_COOLDOWN_TICKS)` and
    /// `(RAM_COOLDOWN_TICKS)`.
    CountDownJump(Timed),
    CountDownRam(Timed),
    /// `LongJumpMidJump`.
    MidJump(Timed),
    /// `LongJumpToRandomPos`.
    Jump {
        t: Timed,
        candidates: Vec<([i32; 3], i32)>,
        initial: Option<Vec3>,
        /// The leap, and the game time it was chosen.
        chosen: Option<(Vec3, i64)>,
        tries: i32,
    },
    /// `RamTarget` and the direction of the charge.
    Ram {
        t: Timed,
        direction: Vec3,
    },
    /// `PrepareRamNearestTarget`. The candidate outlives a stop, as there.
    PrepareRam {
        t: Timed,
        candidate: Option<Candidate>,
        reached_at: Option<i64>,
    },
}
impl Behavior {
    pub fn count_down_jump() -> Self {
        Self::CountDownJump(Timed::new(60, 60))
    }
    pub fn count_down_ram() -> Self {
        Self::CountDownRam(Timed::new(60, 60))
    }
    pub fn mid_jump() -> Self {
        Self::MidJump(Timed::new(MID_JUMP_TIME_OUT, MID_JUMP_TIME_OUT))
    }
    pub fn jump() -> Self {
        Self::Jump {
            t: Timed::new(JUMP_TIME_OUT, JUMP_TIME_OUT),
            candidates: Vec::new(),
            initial: None,
            chosen: None,
            tries: 0,
        }
    }
    pub fn ram() -> Self {
        Self::Ram {
            t: Timed::new(RAM_TIME_OUT, RAM_TIME_OUT),
            direction: Vec3::ZERO,
        }
    }
    pub fn prepare_ram() -> Self {
        Self::PrepareRam {
            t: Timed::new(PREPARE_TIME_OUT, PREPARE_TIME_OUT),
            candidate: None,
            reached_at: None,
        }
    }
    fn timed(&self) -> &Timed {
        match self {
            Self::CountDownJump(t)
            | Self::CountDownRam(t)
            | Self::MidJump(t)
            | Self::Jump { t, .. }
            | Self::Ram { t, .. }
            | Self::PrepareRam { t, .. } => t,
        }
    }
    fn timed_mut(&mut self) -> &mut Timed {
        match self {
            Self::CountDownJump(t)
            | Self::CountDownRam(t)
            | Self::MidJump(t)
            | Self::Jump { t, .. }
            | Self::Ram { t, .. }
            | Self::PrepareRam { t, .. } => t,
        }
    }
    pub fn running(&self) -> bool {
        self.timed().running
    }
    /// Stopped without its stop effects.
    pub fn reset(&mut self) {
        self.timed_mut().running = false;
    }

    /// `Behavior.tryStart`: the memories it asks for, its own check, the
    /// duration draw, then `start`.
    pub fn try_start(&mut self, m: &mut Mob, cx: &mut Bx) -> bool {
        let jump_cooldown = frog::jump_cooldown(m).is_some();
        let ram_cooldown = ram_cooldown(m).is_some();
        let Some(mm) = mem_ref(m) else { return false };
        let ready = match self {
            Self::CountDownJump(_) => jump_cooldown,
            Self::CountDownRam(_) => ram_cooldown,
            Self::MidJump(_) => mm.long_jump_mid_jump.present(),
            Self::Jump { .. } => {
                !jump_cooldown && !mm.long_jump_mid_jump.present() && may_jump(m, cx)
            }
            Self::Ram { .. } => !ram_cooldown && mm.ram_target.present(),
            Self::PrepareRam { .. } => {
                !ram_cooldown && mm.visible_mobs.present() && !mm.ram_target.present()
            }
        };
        if !ready || !cx.begin(self.timed_mut()) {
            return false;
        }
        match self {
            Self::CountDownJump(_) | Self::CountDownRam(_) => {}
            Self::MidJump(_) => {
                m.extra.goat.discard_friction = true;
                set_pose(m, cx.base, cx.w, sync::LONG_JUMPING);
            }
            Self::Jump {
                candidates,
                initial,
                chosen,
                tries,
                ..
            } => {
                let at = cx.base.position();
                *candidates = frog::candidates(block_of(at), JUMP_WIDTH, JUMP_HEIGHT);
                *initial = Some(at);
                *chosen = None;
                *tries = FIND_JUMP_TRIES;
            }
            Self::Ram { direction, .. } => {
                let here = block_of(cx.base.position());
                let Some(target) = mem(m).ram_target.value() else {
                    return true;
                };
                *direction = Vec3::new(
                    f64::from(here[0]) - target.x,
                    0.0,
                    f64::from(here[2]) - target.z,
                )
                .normalize();
                mem(m).walk_target.set(WalkTarget {
                    target: Tracker::Block(block_of(target)),
                    speed: 3.0,
                    close: 0,
                });
            }
            Self::PrepareRam {
                candidate,
                reached_at,
                ..
            } => {
                let w = cx.w;
                let base = &*cx.base;
                if let Some(target) = find_closest(m, base, w, |m, who| may_ram(m, base, w, who)) {
                    *reached_at = None;
                    *candidate = choose(m, cx, target);
                }
            }
        }
        true
    }

    /// `Behavior.canStillUse`.
    fn can_still_use(&self, m: &mut Mob, cx: &mut Bx) -> bool {
        match self {
            Self::CountDownJump(_) => frog::jump_cooldown(m).is_some_and(|t| t > 0),
            Self::CountDownRam(_) => ram_cooldown(m).is_some_and(|t| t > 0),
            Self::MidJump(_) => !cx.base.flags.contains(BaseFlags::ON_GROUND),
            Self::Jump {
                candidates,
                initial,
                chosen,
                tries,
                ..
            } => {
                let valid = *initial == Some(cx.base.position())
                    && *tries > 0
                    && !cx.base.flags.contains(BaseFlags::IN_WATER)
                    && (chosen.is_some() || !candidates.is_empty());
                if !valid && !mem(m).long_jump_mid_jump.present() {
                    let wait = sample(cx, LONG_JUMPS) / 2;
                    frog::set_jump_cooldown(m, Some(i64::from(wait)));
                    mem(m).look_target.clear();
                }
                valid
            }
            Self::Ram { .. } => mem(m).ram_target.present(),
            Self::PrepareRam { candidate, .. } => {
                candidate.is_some_and(|c| cx.w.target_info(c.target).is_some_and(|t| t.alive))
            }
        }
    }

    /// `Behavior.tickOrStop`.
    pub fn tick_or_stop(&mut self, m: &mut Mob, cx: &mut Bx) {
        // CountDownCooldownTicks never times out.
        let counts = matches!(self, Self::CountDownJump(_) | Self::CountDownRam(_));
        if !counts && self.timed().timed_out(cx.now) || !self.can_still_use(m, cx) {
            self.do_stop(m, cx);
            return;
        }
        match self {
            Self::CountDownJump(_) => {
                let left = frog::jump_cooldown(m).map(|t| t - 1);
                frog::set_jump_cooldown(m, left);
            }
            Self::CountDownRam(_) => {
                let left = ram_cooldown(m).map(|t| t - 1);
                set_ram_cooldown(m, left);
            }
            Self::MidJump(_) => {}
            Self::Jump {
                candidates,
                chosen: chosen @ None,
                tries,
                ..
            } => {
                *tries -= 1;
                *chosen = pick_jump(m, cx, candidates).map(|jump| (jump, cx.now));
            }
            Self::Jump {
                chosen: Some((jump, since)),
                ..
            } => {
                if cx.now - *since >= PREPARE_JUMP_DURATION {
                    leap(m, cx, *jump);
                }
            }
            Self::Ram { direction, .. } => ram_tick(m, cx, *direction),
            Self::PrepareRam {
                candidate,
                reached_at,
                ..
            } => prepare_tick(m, cx, candidate, reached_at),
        }
    }

    /// `Behavior.doStop`.
    pub fn do_stop(&mut self, m: &mut Mob, cx: &mut Bx) {
        self.reset();
        match self {
            Self::CountDownJump(_) => frog::set_jump_cooldown(m, None),
            Self::CountDownRam(_) => set_ram_cooldown(m, None),
            Self::MidJump(_) => {
                if cx.base.flags.contains(BaseFlags::ON_GROUND) {
                    // multiply(0.1F, 1.0, 0.1F): the float widened.
                    let slow = f64::from(0.1_f32);
                    cx.base.velocity = cx.base.velocity.multiply(Vec3::new(slow, 1.0, slow));
                    cx.events.push(MobEvent::bound_sound(
                        cx.base,
                        "entity.goat.step",
                        SoundSource::Neutral,
                        2.0,
                        1.0,
                    ));
                }
                m.extra.goat.discard_friction = false;
                set_pose(m, cx.base, cx.w, sync::STANDING);
                mem(m).long_jump_mid_jump.clear();
                let wait = sample(cx, LONG_JUMPS);
                frog::set_jump_cooldown(m, Some(i64::from(wait)));
            }
            // Neither has a stop of its own: a ram that times out keeps its
            // target and charges again.
            Self::Jump { .. } | Self::Ram { .. } => {}
            Self::PrepareRam { .. } => {
                if !mem(m).ram_target.present() {
                    lower_head(m, cx.base, cx.events, false);
                    let wait = rams(cx.synced.read()).0;
                    set_ram_cooldown(m, Some(wait));
                }
            }
        }
    }
}

/// `LongJumpToRandomPos.checkExtraStartConditions`: on the ground, not in
/// water or lava or on honey; else it waits half a cooldown.
fn may_jump(m: &mut Mob, cx: &mut Bx) -> bool {
    let [x, y, z] = block_of(cx.base.position());
    let can = cx.base.flags.contains(BaseFlags::ON_GROUND)
        && !cx.base.flags.contains(BaseFlags::IN_WATER)
        && !cx.base.flags.contains(BaseFlags::IN_LAVA)
        && cx.w.block_name(x, y, z) != "minecraft:honey_block";
    if !can {
        let wait = sample(cx, LONG_JUMPS) / 2;
        frog::set_jump_cooldown(m, Some(i64::from(wait)));
    }
    can
}
/// `LongJumpToRandomPos.pickCandidate`: the first acceptable spot it can reach
/// in an arc but not by an 8 block path. It looks at each one it tries.
fn pick_jump(m: &mut Mob, cx: &mut Bx, candidates: &mut Vec<([i32; 3], i32)>) -> Option<Vec3> {
    let here = block_of(cx.base.position());
    while !candidates.is_empty() {
        let drawn = frog::draw(candidates, cx.level.random().ok()?);
        let Some((target, _)) = drawn else { continue };
        if [here[0], here[2]] == [target[0], target[2]]
            || !frog::default_acceptable_landing(m, cx.w, target)
        {
            continue;
        }
        let [x, y, z] = target.map(|v| f64::from(v) + 0.5);
        let centre = Vec3::new(x, y, z);
        let Some(jump) = frog::optimal_jump_vector(m, cx.base, cx.synced.read(), cx.w, centre)
        else {
            continue;
        };
        mem(m).look_target.set(Tracker::Block(target));
        let walkable = m
            .create_path_raw(cx.base, cx.synced.read(), cx.w, &[target], 0, 8.0)
            .is_some_and(|p| p.reached);
        if !walkable {
            return Some(jump);
        }
    }
    None
}
/// `LongJumpToRandomPos.tick` once prepared: the body's facing, no friction and
/// the arc's velocity, lengthened by jump boost.
fn leap(m: &mut Mob, cx: &mut Bx, jump: Vec3) {
    cx.base.yaw = m.body_yaw;
    m.extra.goat.discard_friction = true;
    cx.base.velocity = frog::boosted(m, jump);
    mem(m).long_jump_mid_jump.set(true);
    let sound = if screaming(cx.synced.read()) {
        "entity.goat.screaming.long_jump"
    } else {
        "entity.goat.long_jump"
    };
    play(cx.base, cx.events, sound, 1.0);
}

/// `Goat.addAdditionalSaveData` and the memories of its brain that have a codec.
pub fn write_nbt(m: &Mob, synced: MobSyncedRef<'_>, map: &mut crate::entity_nbt::EntityTagWriter) {
    use sunrise_core::nbt::Tag;
    map.insert(
        "IsScreamingGoat".into(),
        Tag::Byte(i8::from(screaming(synced))),
    );
    let [left, right] = horns(synced);
    map.insert("HasLeftHorn".into(), Tag::Byte(i8::from(left)));
    map.insert("HasRightHorn".into(), Tag::Byte(i8::from(right)));
    let Some(memories) = animal_brain::saved_memories(map) else {
        return;
    };
    let jump = frog::jump_cooldown(m).map(|t| Tag::Int(t as i32));
    animal_brain::save_memory(memories, JUMP_KEY, jump);
    animal_brain::save_memory(memories, RAM_KEY, ram_cooldown(m).map(Tag::Int));
    animal_brain::write_common_memories(m, memories);
}
const JUMP_KEY: &str = "minecraft:long_jump_cooling_down";
const RAM_KEY: &str = "minecraft:ram_cooldown_ticks";

/// `Goat.readAdditionalSaveData` and the memories [`write_nbt`] saves.
pub fn read_nbt(
    m: &mut Mob,
    base: &EntityBase,
    synced: &mut MobSyncedWork,
    tag: &sunrise_core::nbt::Tag,
) {
    if let Some(slots) = synced.species_mut() {
        slots.set_screaming(crate::entity_nbt::flag(tag, "IsScreamingGoat"));
        let horn = |key| crate::entity_nbt::flag_or(tag, key, true);
        slots.set_horns([horn("HasLeftHorn"), horn("HasRightHorn")]);
    }
    let memories = tag.get("Brain").and_then(|b| b.get("memories"));
    let number = |key: &str| crate::save::number(memories?.get(key)?.get("value"));
    frog::set_jump_cooldown(m, number(JUMP_KEY));
    set_ram_cooldown(m, number(RAM_KEY).map(|t| t as i32));
    animal_brain::read_common_memories(m, base, tag);
}

#[cfg(test)]
mod long_jump_save_tests {
    use super::*;
    use crate::entity_nbt::{mob_from_nbt, mob_to_nbt};
    use crate::mobs::TestMob;
    use std::sync::Arc;
    use sunrise_core::nbt::Tag;

    fn goat() -> TestMob {
        let mut kind = crate::mobs::sensor_scan_tests::kind();
        let k = Arc::make_mut(&mut kind);
        k.id = "minecraft:goat".into();
        k.species = crate::mobs::Species::Goat;
        k.type_key = mod_api::__private::entity_types::GOAT;
        TestMob::new(7, kind, Vec3::new(0.5, 0.0, 0.5), 0.0)
    }

    fn save(m: &Mob, base: &EntityBase, synced: MobSyncedRef<'_>) -> Tag {
        mob_to_nbt(m, base, synced, None, None, |_| None, &Default::default())
    }
    fn with_every_memory() -> TestMob {
        let mut m = goat();
        set_ram_cooldown(&mut m, Some(4321));
        let TestMob { mob, base, .. } = &mut m;
        crate::mobs::animal_brain::ensure_brain(mob, base);
        mem(mob).temptation_cooldown_ticks.set(33);
        mem(mob).is_panicking.set(true);
        m
    }

    /// `GoatAi`'s `LONG_JUMP_COOLDOWN_TICKS` is a brain memory, and
    /// `Brain.Packed` saves every memory: `mob_to_nbt`/`mob_from_nbt` are the
    /// pair `Game::mob_tree_nbt` and `Game::load_mob` go through. Sunrise
    /// counted the cooldown in the goat's memories and wrote no `Brain`, so a
    /// goat that had just long jumped came back ready to jump again.
    #[test]
    fn a_goat_keeps_its_long_jump_cooldown_through_a_save() {
        let mut m = goat();
        assert_eq!(crate::mobs::frog::jump_cooldown(&m), None);
        crate::mobs::frog::set_jump_cooldown(&mut m, Some(57));
        let saved = mob_to_nbt(
            &m.mob,
            &m.base,
            m.synced.read(),
            None,
            None,
            |_| None,
            &Default::default(),
        );
        assert_eq!(
            saved
                .get("Brain")
                .and_then(|b| b.get("memories"))
                .and_then(|b| b.get("minecraft:long_jump_cooling_down")),
            Some(&Tag::compound([("value", Tag::Int(57))])),
            "the save names the ticks left"
        );
        let types = std::collections::HashMap::from([(m.kind.id.clone(), m.kind.clone())]);
        let (_, back, _) = mob_from_nbt(&saved, &types, 2, None).unwrap();
        assert_eq!(
            crate::mobs::frog::jump_cooldown(&back),
            Some(57),
            "the reloaded cooldown"
        );
        // The ram's cooldown, the temptation's and the panic are saved too.
        let mut m = with_every_memory();
        let saved = save(&m.mob, &m.base, m.synced.read());
        let value = |key: &str| {
            let memories = saved.get("Brain")?.get("memories")?;
            memories.get(key)?.get("value").cloned()
        };
        assert_eq!(value(RAM_KEY), Some(Tag::Int(4321)));
        assert_eq!(
            value("minecraft:temptation_cooldown_ticks"),
            Some(Tag::Int(33))
        );
        assert_eq!(value("minecraft:is_panicking"), Some(Tag::Byte(1)));
        let (_, back, _) = mob_from_nbt(&saved, &types, 3, None).unwrap();
        assert_eq!(ram_cooldown(&back), Some(4321));
        let mm = mem_ref(&back).expect("the brain holds the restored memories");
        assert_eq!(mm.temptation_cooldown_ticks.value(), Some(33));
        assert_eq!(mm.is_panicking.value(), Some(true));
        // A cooldown at 0 is still a memory: it is erased the tick after.
        set_ram_cooldown(&mut m, Some(0));
        let saved = save(&m.mob, &m.base, m.synced.read());
        let (_, back, _) = mob_from_nbt(&saved, &types, 4, None).unwrap();
        assert_eq!(ram_cooldown(&back), Some(0));
        // No cooldown writes no memory, even over a compound that names one.
        let cooled_off = goat();
        let saved = mob_to_nbt(
            &cooled_off.mob,
            &cooled_off.base,
            cooled_off.synced.read(),
            Some(&saved),
            None,
            |_| None,
            &Default::default(),
        );
        assert_eq!(
            saved
                .get("Brain")
                .and_then(|b| b.get("memories"))
                .and_then(|b| b.get("minecraft:long_jump_cooling_down")),
            None,
            "no cooldown, no key"
        );
    }
}

#[cfg(test)]
mod sound_tests {
    use super::*;
    use crate::mobs::TestMob;

    #[test]
    fn ram_sound_keeps_a_silent_emitters_identity_and_does_not_draw_its_random() {
        let mut kind = crate::mobs::sensor_scan_tests::kind();
        let k = std::sync::Arc::make_mut(&mut kind);
        k.id = "minecraft:goat".into();
        k.species = super::super::Species::Goat;
        let mut goat = TestMob::new(37, kind, Vec3::new(0.123456789, 64.0, -3.25), 0.0);
        goat.synced.set_silent(true);
        let mut expected = goat.random.clone();
        let mut events = Vec::new();
        play(&goat.base, &mut events, "entity.goat.ram_impact", 1.0);
        let [
            MobEvent::BoundSound {
                mob,
                sound,
                at,
                source,
                volume,
                pitch,
            },
        ] = &events[..]
        else {
            panic!("the level sound must survive Silent and retain its emitter");
        };
        assert_eq!(
            (*mob, *sound, *source),
            (37, "entity.goat.ram_impact", SoundSource::Neutral)
        );
        assert_eq!(*at, [0.123456789, 64.0, -3.25]);
        assert_eq!((*volume, *pitch), (1.0, 1.0));
        assert_eq!(goat.random.next_long(), expected.next_long());
    }
}

#[cfg(test)]
mod ram_tests {
    use super::*;
    use crate::mobs::TestMob;
    use crate::mobs::world::{test_player, with_test_world};

    fn fake_goat() -> std::sync::Arc<super::super::MobType> {
        let mut kind = crate::mobs::sensor_scan_tests::kind();
        let k = std::sync::Arc::make_mut(&mut kind);
        k.species = super::super::Species::Goat;
        k.food = std::sync::Arc::from(["minecraft:wheat".to_string()]);
        kind
    }

    fn cool(goat: &mut TestMob, jump: Option<i64>, ram: Option<i32>) {
        frog::set_jump_cooldown(goat, jump);
        set_ram_cooldown(goat, ram);
    }
    fn think(goat: &mut TestMob, w: &MobWorld, level: &mut crate::health::TestLevel) -> String {
        let TestMob { mob, base, synced } = goat;
        let mut events = Vec::new();
        crate::mobs::animal_brain::tick(mob, base, synced, w, &mut level.level(), &mut events);
        crate::mobs::animal_brain::describe(mob).unwrap().0
    }

    /// `GoatAi.updateActivity`: RAM, then LONG_JUMP, then IDLE. A player with
    /// goat food keeps the first two away, and idle asks for both cooldowns, so
    /// a goat that is fed as one runs out stays in the activity it is in.
    #[test]
    #[ignore = "daily"]
    fn the_cooldowns_and_the_food_choose_the_goats_activity() {
        let kind = fake_goat();
        let ran = with_test_world(&[], |w, _| {
            let mut level = crate::health::TestLevel::new(0);
            let mut goat = TestMob::new(7, kind.clone(), Vec3::new(0.5, 64.0, 0.5), 0.0);
            goat.attrs.follow_range = 16.0;
            cool(&mut goat, Some(900), Some(900));
            assert_eq!(think(&mut goat, w, &mut level), "core|idle");
            let mut fed = w.clone();
            let mut p = test_player(Vec3::new(0.5, 64.0, 3.5));
            p.main_hand = Some("minecraft:wheat".into());
            fed.player = Some(p);
            for _ in 0..20 {
                think(&mut goat, &fed, &mut level);
            }
            cool(&mut goat, Some(900), None);
            assert_eq!(think(&mut goat, &fed, &mut level), "core|idle");
            for _ in 0..20 {
                think(&mut goat, w, &mut level);
            }
            cool(&mut goat, Some(900), None);
            assert_eq!(think(&mut goat, w, &mut level), "core|ram");
            cool(&mut goat, None, Some(900));
            mem(&mut goat).walk_target.clear();
            assert_eq!(think(&mut goat, w, &mut level), "core|long_jump");
        });
        assert!(ran, "vanilla data is missing");
    }

    /// `finishRam` samples the wait from the level's random, not the goat's.
    #[test]
    #[ignore = "daily"]
    fn a_finished_ram_draws_its_wait_from_the_level() {
        let kind = fake_goat();
        let ran = with_test_world(&[], |w, _| {
            let mut goat = TestMob::new(7, kind.clone(), Vec3::new(0.5, 64.0, 0.5), 0.0);
            let mut level = crate::health::TestLevel::new(5);
            let mut same = sunrise_core::random::LegacyRandom::new(5);
            let wait = same.next_int_between_inclusive(600, 6000).ok();
            think(&mut goat, w, &mut crate::health::TestLevel::new(0));
            let mut own = goat.random.clone();
            mem(&mut goat).ram_target.set(Vec3::ZERO);
            let TestMob { mob, base, synced } = &mut goat;
            finish_ram(
                mob,
                &mut Bx {
                    w,
                    base,
                    synced,
                    level: &mut level.level(),
                    events: &mut Vec::new(),
                    now: 0,
                },
            );
            assert_eq!(ram_cooldown(&goat), wait);
            assert!(!mem(&mut goat).ram_target.present());
            assert_eq!(goat.random.next_long(), own.next_long());
        });
        assert!(ran, "vanilla data is missing");
    }

    /// `RamTarget.tick` posts the hit (`noAggroMobAttack`) and then its push,
    /// which names the damage the victim's `applyItemBlocking` runs again on.
    #[test]
    #[ignore = "daily"]
    fn a_ram_posts_the_hits_damage_with_its_push() {
        let kind = fake_goat();
        let ran = with_test_world(&[], |w, _| {
            let mut w = w.clone();
            w.player = Some(test_player(Vec3::new(0.5, 64.0, 0.5)));
            let mut goat = TestMob::new(7, kind.clone(), Vec3::new(0.5, 64.0, 0.5), 0.0);
            goat.attrs.attack_damage = 2.0;
            goat.ai.speed = 3.0;
            let TestMob { mob, base, .. } = &mut goat;
            crate::mobs::animal_brain::ensure_brain(mob, base);
            let mut damage = crate::health::TestLevel::new(0);
            let mut events = Vec::new();
            ram_tick(
                &mut goat.mob,
                &mut Bx {
                    w: &w,
                    base: &mut goat.base,
                    synced: &mut goat.synced,
                    level: &mut damage.level(),
                    events: &mut events,
                    now: 0,
                },
                Vec3::new(0.0, 0.0, 1.0),
            );
            assert!(matches!(
                events[0],
                MobEvent::DamagePlayer {
                    amount: 2.0,
                    kind: "minecraft:mob_attack_no_aggro",
                    ..
                }
            ));
            let push = events
                .iter()
                .find_map(|e| match e {
                    MobEvent::Knockback {
                        target: Who::Player,
                        power,
                        x,
                        z,
                        apply_blocking,
                        ..
                    } => Some((*power, *x, *z, *apply_blocking)),
                    _ => None,
                })
                .unwrap_or_else(|| panic!("the ram posts no push: {events:?}"));
            // clamp(3.0 * 1.65, 0.2, 3.0) * 2.5, and the hit's damage for the
            // victim's second `applyItemBlocking`.
            assert_eq!(push, (7.5, 0.0, 1.0, Some(2.0)));
        });
        assert!(ran, "vanilla data is missing");
    }
}

#[cfg(test)]
#[path = "goat_ram_tests.rs"]
mod goat_ram_tests;
