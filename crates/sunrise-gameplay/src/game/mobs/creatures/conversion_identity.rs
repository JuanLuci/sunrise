//! What a converted mob carries over that lives outside `Mob`: its tags, its team, its portal
//! cooldown, its custom data and its mods' attachments (`Mob.convertTo`).

impl crate::game::ServerGame<'_> {
    /// Transfer the entity-owned state that is stored outside `Mob`. `to` must be in the level: its
    /// tags live in its row there.
    pub(in crate::game) fn transfer_conversion_identity(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        from: u32,
        to: u32,
        to_uuid: [i32; 4],
    ) {
        use crate::game::commands::Target;
        use sunrise_core::nbt::Tag;
        use sunrise_sim::save::uuid_text;

        let tags = self.tags_of(lp, Target::Mob(from));
        if !tags.is_empty() {
            self.set_entity_tags(lp, Target::Mob(to), &tags);
        }
        self.load_scoreboard();
        let old_name = uuid_text(self.uuid_for(lp, from));
        let team = self
            .common
            .score
            .board
            .players_team(&old_name)
            .map(|t| t.name.clone());
        if let Some(team) = team {
            let new_name = uuid_text(to_uuid);
            self.common.score.board.add_to_team(&new_name, &team);
            self.common.score.board.remove_from_team(&old_name);
        }
        let portals = &mut lp.lv.portal_states.entities;
        if let Some(cooldown) = portals.get(&from).map(|p| p.cooldown)
            && cooldown != 0
        {
            portals.insert(
                to,
                sunrise_sim::nether_portal::PortalState {
                    cooldown,
                    process: None,
                },
            );
        }
        // `ConversionType.COMPONENTS_TO_COPY`: the custom data, which a mob keeps in its saved compound.
        let store = &lp.common.lv.store;
        let [from_key, to_key] = [from, to]
            .map(|id| sunrise_gameplay_common::game::commands_common::entity_key_of(store, id));
        if let (Some(from_key), Some(to_key)) = (from_key, to_key)
            && let Some(data @ Tag::Compound(_)) =
                store.raw(from_key).and_then(|raw| raw.get("data")).cloned()
        {
            let mut raw = match store.raw(to_key).cloned() {
                Some(Tag::Compound(raw)) => raw,
                _ => Default::default(),
            };
            raw.insert("data".into(), data);
            self.edit_server(lp)
                .replace_raw(to_key, Some(Tag::Compound(raw)));
        }
    }
    /// `IEntityExtension.copyAttachmentsFrom(from, false)` (NeoForge's conversion copy): every
    /// attachment of the old mob with a codec, a mod's that isn't loaded included, goes to the
    /// new mob of type `kind` through its saved form, over what the new mob's construction
    /// gave it. A value without a codec stays behind. The copy is not synced on its own: the new
    /// mob's spawn carries its synced values. A mob with no attachments costs one lookup.
    pub(in crate::game) fn copy_conversion_attachments(
        &mut self,
        lp: &mut crate::game::server_side::ServerTurn,
        from: u32,
        to: u32,
        kind: &str,
    ) {
        let encode_context = self.attachment_codec_context(lp);
        let Some(saved) = self.common.entity_attachments.get(&from).map(|map| {
            map.to_nbt_for_save(encode_context.as_ref(), |owner, namespace, name, error| {
                mod_api::__private::report_attachment_clone_error(
                    mod_api::Holder::Entity(from),
                    owner,
                    namespace,
                    name,
                    error,
                );
            })
        }) else {
            return;
        };
        if saved.is_empty() {
            return;
        }
        // The new mob is constructed (`EntityConstructing`) before the copy, as `convertTo`
        // builds it before `copyAttachmentsFrom`, so the copy wins key by key.
        self.initialize_entity(lp, mod_api::Holder::Entity(to), kind);
        self.common
            .entity_attachments
            .entry(to)
            .or_default()
            .read_saved_over(saved);
    }
}

use sunrise_gameplay_common::game::entity_initialization_common::EntityInitializationCommonGameExt1 as _;
