# A happy ghast is made with its brain

A happy ghast now gets its brain when it is made, at any age, as in vanilla. `register_behaviors` runs on it then and takes a behavior; before, it ran only on a ghastling, at its first AI step.

Only the brain of a ghastling ticks. A behavior added to a grown happy ghast is accepted and never starts, unless `/data` makes the ghast a ghastling again. When a ghastling grows up, its running behaviors stop. To make a grown one act, add a goal in `register_goals`.
