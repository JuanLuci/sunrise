//! The `living_conversion_pre` hooks and helpers: declarations the mod API generator reads (see `hooks/mod.rs`).

pub trait Hooks {
    /// A mob is about to convert into another type (NeoForge's
    /// `LivingConversionEvent.Pre`, vanilla's `Mob.convertTo`): a zombie
    /// drowning, a piglin or hoglin in the Overworld, a tadpole growing, a
    /// mooshroom sheared by a dispenser, a pig or villager struck by
    /// lightning, a zombie villager cured. `outcome` is the new type. Set
    /// `cancel` to keep the mob as it is; a drowning zombie starts its timers
    /// again, and a cure tries again in the next tick. Not told: a mooshroom a
    /// player shears, a villager turned by a zombie.
    #[hook(
        dispatch = "flat",
        side = "server",
        contract = "cancel",
        out = "cancel",
        neoforge = "LivingConversionEvent.Pre",
        cancellable = true
    )]
    fn living_conversion_pre(entity: u32, kind: &str, outcome: &str, cancel: &mut bool);
}
