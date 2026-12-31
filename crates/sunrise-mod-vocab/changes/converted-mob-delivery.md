# A converted mob has its tags when it joins, and the cure asks the conversion hooks

A mob that turned into another lost its tags. The new mob now has them, its team and its portal cooldown when `entity_join` runs on it.

The cure of a zombie villager is now an ordinary conversion. It posts the living conversion events: the one before can cancel it, and then the cure tries again in the next tick; the one after has the new villager. The villager's spawn is finalized after it got the zombie villager's data, not before, so a finalize hook sees the final trades and gossip.
