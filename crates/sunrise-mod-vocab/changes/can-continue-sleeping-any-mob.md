# `can_continue_sleeping` hears every sleeping mob

Any mob saved with a `sleeping_pos` now lies in its bed, as in vanilla, so `can_continue_sleeping` also runs for it each tick. Before, only villagers and wandering traders could sleep. `kind` says which mob it is; the signature did not change.

`living_is_sleeping` is true and `living_sleeping_pos` gives the bed for these mobs too; both used to answer only for villagers and wandering traders. A fox with a bed can answer false to the first and still have the second, since it sleeps by its own flag.
