//! The pushes of `LivingEntity.pushEntities`: the stack a mob rides.
use super::MobWorld;

/// `Entity.getRootVehicle` of `id`: the bottom of its stack of vehicles
/// (itself when it rides nothing).
pub(super) fn root_vehicle(w: &MobWorld, id: u32) -> u32 {
    vehicles(w, id).last().unwrap_or(id)
}
/// `EntitySelector.notRiding(mob)`, the other way round: `rider` sits on `mob`, or on something that does.
pub(super) fn rides_on(w: &MobWorld, rider: u32, mob: u32) -> bool {
    vehicles(w, rider).any(|v| v == mob)
}
/// What `id` rides, from its own vehicle down to the bottom of the stack.
fn vehicles<'a>(w: &'a MobWorld<'_>, id: u32) -> impl Iterator<Item = u32> + 'a {
    // A stack of riders is short; the bound only guards a broken loop.
    std::iter::successors(w.rides.vehicle(id), |&v| w.rides.vehicle(v)).take(16)
}
