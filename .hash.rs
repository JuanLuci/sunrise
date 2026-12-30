//! The names of the fields each type of entity reads of its data: the common ones and what the types
//! add. A name it doesn't read is not in its next save.
use std::sync::LazyLock;
use sunrise_core::fast_hash::{FxHashMap, FxHashSet};
use sunrise_core::nbt::JavaString;

/// Those of every entity, the common ones first.
const EVERY: &[&str] = &[
    "id",
    "Pos",
    "Motion",
    "Rotation",
    "fall_distance",
    "Fire",
    "Air",
    "OnGround",
    "Invulnerable",
    "invulnerable_time",
    "PortalCooldown",
    "UUID",
    "CustomName",
    "CustomNameVisible",
    "Silent",
    "NoGravity",
    "Glowing",
    "TicksFrozen",
    "HasVisualFire",
    "data",
    "Tags",
    "Team",
    "Passengers",
];
const LIVING: &[&str] = &[
    "AbsorptionAmount",
    "attributes",
    "active_effects",
    "Health",
    "HurtTime",
    "DeathTime",
    "FallFlying",
    "sleeping_pos",
    "Brain",
    "last_hurt_by_player",
    "last_hurt_by_player_memory_time",
    "last_hurt_by_mob",
    "ticks_since_last_hurt_by_mob",
    "equipment",
    "locator_bar_icon",
    "current_impulse_context_reset_grace_time",
    "current_explosion_impact_pos",
];
const MOB: &[&str] = &[
    "CanPickUpLoot",
    "PersistenceRequired",
    "drop_chances",
    "home_radius",
    "home_pos",
    "LeftHanded",
    "DeathLootTable",
    "DeathLootTableSeed",
    "NoAI",
    "leash",
];
const AGEABLE: &[&str] = &["Age", "ForcedAge", "AgeLocked"];
const ANIMAL: &[&str] = &["InLove", "LoveCause"];
const HORSE: &[&str] = &["EatingHaystack", "Bred", "Temper", "Tame", "Owner"];
const CHESTED: &[&str] = &["ChestedHorse", "Items"];
const LLAMA: &[&str] = &["Strength", "Variant"];
const CAMEL: &[&str] = &["LastPoseTick"];
const TAMED: &[&str] = &["Owner", "Sitting"];
const ANGRY: &[&str] = &["anger_end_time", "AngerTime", "angry_at"];
const PATROL: &[&str] = &["patrol_target", "PatrolLeader", "Patrolling"];
const RAIDER: &[&str] = &["Wave", "CanJoinRaid", "RaidId"];
const CASTER: &[&str] = &["SpellTicks"];
const FISH: &[&str] = &["FromBucket"];
const ZOMBIE: &[&str] = &[
    "IsBaby",
    "CanBreakDoors",
    "InWaterTime",
    "DrownedConversionTime",
];
const PIGLIN: &[&str] = &[
    "CanPickUpLoot",
    "IsImmuneToZombification",
    "TimeInOverworld",
];
const CARRIER: &[&str] = &["Inventory"];
const TRADER: &[&str] = &["Offers"];
const PROJECTILE: &[&str] = &["Owner", "LeftOwner", "HasBeenShot", "can_break"];
const ARROW: &[&str] = &[
    "life",
    "inBlockState",
    "shake",
    "inGround",
    "damage",
    "pickup",
    "crit",
    "PierceLevel",
    "SoundEvent",
    "item",
    "weapon",
];
const HURTING: &[&str] = &["acceleration_power"];
const DISPLAY: &[&str] = &[
    "transformation",
    "interpolation_duration",
    "start_interpolation",
    "teleport_duration",
    "billboard",
    "view_range",
    "shadow_radius",
    "shadow_strength",
    "width",
    "height",
    "glow_color_override",
    "brightness",
];
const CART: &[&str] = &[
    "DisplayState",
    "DisplayOffset",
    "FlippedRotation",
    "HasTicked",
];
const CONTAINER: &[&str] = &["LootTable", "LootTableSeed", "Items"];
const LEASHED: &[&str] = &["leash"];
const ATTACHED: &[&str] = &["block_pos"];
const CUBE: &[&str] = &["Size", "wasOnGround"];
const THROWN: &[&str] = &["Item"];

/// What the types read beside [`EVERY`]. A type that isn't here isn't vanilla's or has no saved data.
const OWN: &[(&[&str], &[&[&str]])] = &[
    (
        &["area_effect_cloud"],
        &[&[
            "Age",
            "Duration",
            "WaitTime",
            "ReapplicationDelay",
            "DurationOnUse",
            "RadiusOnUse",
            "RadiusPerTick",
            "Radius",
            "Owner",
            "custom_particle",
            "potion_contents",
            "potion_duration_scale",
        ]],
    ),
    (&["end_crystal"], &[&["beam_target", "ShowBottom"]]),
    (&["evoker_fangs"], &[&["Warmup", "Owner"]]),
    (&["experience_orb"], &[&["Health", "Age", "Value", "Count"]]),
    (&["eye_of_ender"], &[&["Item"]]),
    (
        &["falling_block"],
        &[&[
            "BlockState",
            "Time",
            "HurtEntities",
            "FallHurtAmount",
            "FallHurtMax",
            "DropItem",
            "TileEntityData",
            "CancelDrop",
        ]],
    ),
    (
        &["interaction"],
        &[&["width", "height", "attack", "interaction", "response"]],
    ),
    (
        &["item"],
        &[&["Health", "Age", "PickupDelay", "Owner", "Thrower", "Item"]],
    ),
    (&["leash_knot", "lightning_bolt", "marker"], &[]),
    (
        &["ominous_item_spawner"],
        &[&["item", "spawn_item_after_ticks"]],
    ),
    (
        &["tnt"],
        &[&["fuse", "block_state", "explosion_power", "owner"]],
    ),
    (&["cushion"], &[ATTACHED, &["color"]]),
    (
        &["glow_item_frame", "item_frame"],
        &[
            ATTACHED,
            &[
                "Item",
                "ItemRotation",
                "ItemDropChance",
                "Facing",
                "Invisible",
                "Fixed",
            ],
        ],
    ),
    (&["painting"], &[ATTACHED, &["facing", "variant"]]),
    (
        &["command_block_minecart"],
        &[
            CART,
            &[
                "Command",
                "SuccessCount",
                "TrackOutput",
                "LastOutput",
                "UpdateLastExecution",
                "LastExecution",
            ],
        ],
    ),
    (&["furnace_minecart"], &[CART, &["PushX", "PushZ", "Fuel"]]),
    (&["minecart"], &[CART]),
    (
        &["spawner_minecart"],
        &[
            CART,
            &[
                "Delay",
                "MinSpawnDelay",
                "MaxSpawnDelay",
                "SpawnData",
                "SpawnPotentials",
                "SpawnCount",
                "SpawnRange",
                "MaxNearbyEntities",
                "RequiredPlayerRange",
            ],
        ],
    ),
    (
        &["tnt_minecart"],
        &[CART, &["fuse", "explosion_power", "explosion_speed_factor"]],
    ),
    (&["chest_minecart"], &[CART, CONTAINER]),
    (&["hopper_minecart"], &[CART, CONTAINER, &["Enabled"]]),
    (&["block_display"], &[DISPLAY, &["block_state"]]),
    (&["item_display"], &[DISPLAY, &["item", "item_display"]]),
    (
        &["text_display"],
        &[
            DISPLAY,
            &[
                "line_width",
                "text_opacity",
                "background",
                "shadow",
                "see_through",
                "default_background",
                "alignment",
                "text",
            ],
        ],
    ),
    (
        &["armor_stand"],
        &[
            LIVING,
            &[
                "Invisible",
                "Small",
                "ShowArms",
                "DisabledSlots",
                "NoBasePlate",
                "Marker",
                "Pose",
            ],
        ],
    ),
    (
        &["mannequin"],
        &[
            LIVING,
            &[
                "profile",
                "hidden_layers",
                "main_hand",
                "pose",
                "immovable",
                "hide_description",
                "description",
            ],
        ],
    ),
    (&["bat"], &[LIVING, MOB, &["BatFlags"]]),
    (
        &[
            "blaze",
            "breeze",
            "cave_spider",
            "elder_guardian",
            "giant",
            "guardian",
            "parched",
            "silverfish",
            "spider",
            "stray",
            "wither_skeleton",
        ],
        &[LIVING, MOB],
    ),
    (&["bogged"], &[LIVING, MOB, &["sheared"]]),
    (
        &["copper_golem"],
        &[LIVING, MOB, &["next_weather_age", "weather_state"]],
    ),
    (&["creaking"], &[LIVING, MOB, &["home_pos"]]),
    (
        &["creeper"],
        &[
            LIVING,
            MOB,
            &["powered", "Fuse", "ExplosionRadius", "ignited"],
        ],
    ),
    (
        &["ender_dragon"],
        &[
            LIVING,
            MOB,
            &["DragonPhase", "DragonDeathTime", "sitting_damage_received"],
        ],
    ),
    (&["endermite"], &[LIVING, MOB, &["Lifetime"]]),
    (&["ghast"], &[LIVING, MOB, &["ExplosionPower"]]),
    (&["phantom"], &[LIVING, MOB, &["anchor_pos", "size"]]),
    (
        &["shulker"],
        &[LIVING, MOB, &["AttachFace", "Peek", "Color"]],
    ),
    (
        &["skeleton"],
        &[LIVING, MOB, &["FreezingTime", "StrayConversionTime"]],
    ),
    (&["snow_golem"], &[LIVING, MOB, &["Pumpkin"]]),
    (
        &["vex"],
        &[LIVING, MOB, &["bound_pos", "life_ticks", "owner"]],
    ),
    (&["warden"], &[LIVING, MOB, &["anger", "listener"]]),
    (&["wither"], &[LIVING, MOB, &["Invul"]]),
    (&["zoglin"], &[LIVING, MOB, &["IsBaby"]]),
    (
        &["dolphin"],
        &[LIVING, MOB, AGEABLE, &["GotFish", "Moistness"]],
    ),
    (
        &["glow_squid"],
        &[LIVING, MOB, AGEABLE, &["DarkTicksRemaining"]],
    ),
    (&["squid"], &[LIVING, MOB, AGEABLE]),
    (
        &["armadillo"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["state", "scute_time"]],
    ),
    (
        &["axolotl"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["Variant", "FromBucket"]],
    ),
    (
        &["chicken"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            &["IsChickenJockey", "EggLayTime", "sound_variant", "variant"],
        ],
    ),
    (
        &["cow", "pig"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["sound_variant", "variant"]],
    ),
    (
        &["fox"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            &["Trusted", "Sleeping", "Type", "Sitting", "Crouching"],
        ],
    ),
    (&["frog"], &[LIVING, MOB, AGEABLE, ANIMAL, &["variant"]]),
    (
        &["goat"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            &["IsScreamingGoat", "HasLeftHorn", "HasRightHorn"],
        ],
    ),
    (
        &["happy_ghast"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["still_timeout"]],
    ),
    (
        &["hoglin"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            &[
                "IsImmuneToZombification",
                "TimeInOverworld",
                "CannotBeHunted",
            ],
        ],
    ),
    (
        &["mooshroom"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["Type", "stew_effects"]],
    ),
    (&["ocelot"], &[LIVING, MOB, AGEABLE, ANIMAL, &["Trusting"]]),
    (
        &["panda"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["MainGene", "HiddenGene"]],
    ),
    (
        &["rabbit"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            &["RabbitType", "MoreCarrotTicks"],
        ],
    ),
    (
        &["sheep"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["Sheared", "Color"]],
    ),
    (&["sniffer", "strider"], &[LIVING, MOB, AGEABLE, ANIMAL]),
    (
        &["turtle"],
        &[LIVING, MOB, AGEABLE, ANIMAL, &["home_pos", "has_egg"]],
    ),
    (
        &["bee"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            ANGRY,
            &[
                "HasNectar",
                "HasStung",
                "TicksSincePollination",
                "CannotEnterHiveTicks",
                "CropsGrownSincePollination",
                "hive_pos",
                "flower_pos",
            ],
        ],
    ),
    (&["polar_bear"], &[LIVING, MOB, AGEABLE, ANIMAL, ANGRY]),
    (
        &["horse"],
        &[LIVING, MOB, AGEABLE, ANIMAL, HORSE, &["Variant"]],
    ),
    (
        &["skeleton_horse"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            HORSE,
            &["SkeletonTrap", "SkeletonTrapTime"],
        ],
    ),
    (&["zombie_horse"], &[LIVING, MOB, AGEABLE, ANIMAL, HORSE]),
    (
        &["camel", "camel_husk"],
        &[LIVING, MOB, AGEABLE, ANIMAL, HORSE, CAMEL],
    ),
    (
        &["donkey", "mule"],
        &[LIVING, MOB, AGEABLE, ANIMAL, HORSE, CHESTED],
    ),
    (
        &["llama"],
        &[LIVING, MOB, AGEABLE, ANIMAL, HORSE, CHESTED, LLAMA],
    ),
    (
        &["trader_llama"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            HORSE,
            CHESTED,
            LLAMA,
            &["DespawnDelay"],
        ],
    ),
    (
        &["cat"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            TAMED,
            &["sound_variant", "CollarColor", "variant"],
        ],
    ),
    (&["nautilus"], &[LIVING, MOB, AGEABLE, ANIMAL, TAMED]),
    (
        &["parrot"],
        &[LIVING, MOB, AGEABLE, ANIMAL, TAMED, &["Variant"]],
    ),
    (
        &["zombie_nautilus"],
        &[LIVING, MOB, AGEABLE, ANIMAL, TAMED, &["variant"]],
    ),
    (
        &["wolf"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            ANIMAL,
            TAMED,
            ANGRY,
            &["CollarColor", "sound_variant", "variant"],
        ],
    ),
    (
        &["villager"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            CARRIER,
            TRADER,
            &[
                "VillagerData",
                "VillagerDataFinalized",
                "FoodLevel",
                "Gossips",
                "Xp",
                "LastRestock",
                "LastGossipDecay",
                "RestocksToday",
            ],
        ],
    ),
    (
        &["wandering_trader"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            CARRIER,
            TRADER,
            &["DespawnDelay", "wander_target"],
        ],
    ),
    (&["magma_cube", "slime"], &[LIVING, MOB, AGEABLE, CUBE]),
    (
        &["sulfur_cube"],
        &[
            LIVING,
            MOB,
            AGEABLE,
            CUBE,
            &["pickup_timer", "from_bucket", "fuse"],
        ],
    ),
    (&["enderman"], &[LIVING, MOB, ANGRY, &["carriedBlockState"]]),
    (&["iron_golem"], &[LIVING, MOB, ANGRY, &["PlayerCreated"]]),
    (
        &["allay"],
        &[LIVING, MOB, CARRIER, &["listener", "DuplicationCooldown"]],
    ),
    (&["cod"], &[LIVING, MOB, FISH]),
    (&["pufferfish"], &[LIVING, MOB, FISH, &["PuffState"]]),
    (&["salmon"], &[LIVING, MOB, FISH, &["type"]]),
    (&["tadpole"], &[LIVING, MOB, FISH, &["Age", "AgeLocked"]]),
    (&["tropical_fish"], &[LIVING, MOB, FISH, &["Variant"]]),
    (
        &["ravager"],
        &[
            LIVING,
            MOB,
            PATROL,
            RAIDER,
            &["AttackTick", "StunTick", "RoarTick"],
        ],
    ),
    (&["vindicator"], &[LIVING, MOB, PATROL, RAIDER, &["Johnny"]]),
    (&["witch"], &[LIVING, MOB, PATROL, RAIDER]),
    (&["pillager"], &[LIVING, MOB, PATROL, RAIDER, CARRIER]),
    (
        &["evoker", "illusioner"],
        &[LIVING, MOB, PATROL, RAIDER, CASTER],
    ),
    (&["piglin_brute"], &[LIVING, MOB, PIGLIN]),
    (
        &["piglin"],
        &[LIVING, MOB, PIGLIN, CARRIER, &["IsBaby", "CannotHunt"]],
    ),
    (&["drowned", "husk", "zombie"], &[LIVING, MOB, ZOMBIE]),
    (
        &["zombie_villager"],
        &[
            LIVING,
            MOB,
            ZOMBIE,
            &[
                "VillagerData",
                "VillagerDataFinalized",
                "Offers",
                "Gossips",
                "ConversionTime",
                "ConversionPlayer",
                "Xp",
            ],
        ],
    ),
    (&["zombified_piglin"], &[LIVING, MOB, ZOMBIE, ANGRY]),
    (
        &["firework_rocket"],
        &[
            PROJECTILE,
            &["Life", "LifeTime", "FireworksItem", "ShotAtAngle"],
        ],
    ),
    (&["llama_spit"], &[PROJECTILE]),
    (
        &["shulker_bullet"],
        &[PROJECTILE, &["Steps", "TXD", "TYD", "TZD", "Dir", "Target"]],
    ),
    (&["arrow"], &[PROJECTILE, ARROW]),
    (&["spectral_arrow"], &[PROJECTILE, ARROW, &["Duration"]]),
    (&["trident"], &[PROJECTILE, ARROW, &["DealtDamage"]]),
    (
        &["breeze_wind_charge", "dragon_fireball", "wind_charge"],
        &[PROJECTILE, HURTING],
    ),
    (
        &["fireball"],
        &[PROJECTILE, HURTING, &["Item", "ExplosionPower"]],
    ),
    (&["small_fireball"], &[PROJECTILE, HURTING, &["Item"]]),
    (&["wither_skull"], &[PROJECTILE, HURTING, &["dangerous"]]),
    (
        &[
            "egg",
            "ender_pearl",
            "experience_bottle",
            "lingering_potion",
            "snowball",
            "splash_potion",
        ],
        &[PROJECTILE, THROWN],
    ),
    (
        &[
            "acacia_chest_boat",
            "birch_chest_boat",
            "cherry_chest_boat",
            "dark_oak_chest_boat",
            "jungle_chest_boat",
            "mangrove_chest_boat",
            "oak_chest_boat",
            "pale_oak_chest_boat",
            "poplar_chest_boat",
            "spruce_chest_boat",
            "bamboo_chest_raft",
        ],
        &[LEASHED, CONTAINER],
    ),
    (
        &[
            "acacia_boat",
            "birch_boat",
            "cherry_boat",
            "dark_oak_boat",
            "jungle_boat",
            "mangrove_boat",
            "oak_boat",
            "pale_oak_boat",
            "poplar_boat",
            "spruce_boat",
            "bamboo_raft",
        ],
        &[LEASHED],
    ),
];

/// The fields an entity type reads. Each field of each entity a chunk loads is asked for, so its
/// name is looked up instead of compared with each.
pub(super) struct Read(&'static FxHashSet<JavaString>); // LOOKUP

impl Read {
    pub(super) fn of(kind: &str) -> Option<Self> {
        // LOOKUP
        static READ: LazyLock<FxHashMap<&str, FxHashSet<JavaString>>> = LazyLock::new(|| {
            let read = |own: &[&[&str]]| {
                let names = EVERY.iter().chain(own.iter().copied().flatten());
                names.map(|name| JavaString::from(*name)).collect()
            };
            let types = OWN
                .iter()
                .flat_map(|(kinds, own)| kinds.iter().map(|kind| (*kind, *own)));
            types.map(|(kind, own)| (kind, read(own))).collect()
        });
        READ.get(kind.strip_prefix("minecraft:")?).map(Self)
    }

    pub(super) fn has(&self, name: &JavaString) -> bool {
        self.0.contains(name)
    }
}
