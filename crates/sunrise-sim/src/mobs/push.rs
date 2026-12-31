//! The pushes of `LivingEntity.pushEntities`: the stack a mob rides.
use super::MobWorld;

/// `Entity.getRootVehicle` of `id`: the bottom of its stack of vehicles
/// (itself when it rides nothing).
pub(super) fn root_vehicle(w: &MobWorld, id: u32) -> u32 {
    vehicles(w, id).last().unwrap_or(id)
}
/// Whether `mob` is among the first `depth` vehicles under `rider`: 1 for the one it sits on.
pub(super) fn rides_within(w: &MobWorld, rider: u32, mob: u32, depth: usize) -> bool {
    vehicles(w, rider).take(depth).any(|v| v == mob)
}
/// Whether `rider` sits on `mob`, or on something that does.
pub fn rides_on(w: &MobWorld, rider: u32, mob: u32) -> bool {
    rides_within(w, rider, mob, usize::MAX)
}
/// What `id` rides, from its own vehicle down to the bottom of the stack.
fn vehicles<'a>(w: &'a MobWorld<'_>, id: u32) -> impl Iterator<Item = u32> + 'a {
    // A stack of riders is short; the bound only guards a broken loop.
    std::iter::successors(w.rides.vehicle(id), |&v| w.rides.vehicle(v)).take(16)
}
