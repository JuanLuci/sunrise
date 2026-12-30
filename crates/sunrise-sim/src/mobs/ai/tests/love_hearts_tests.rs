use super::*;
use std::sync::Arc;

/// `Animal.aiStep` on a server: every tenth tick of love draws a heart's speed and place and sends nothing, so
/// the animal's random goes on as in vanilla while the players only see the hearts of entity event 18.
#[test]
#[ignore = "daily"]
fn an_animal_in_love_draws_its_hearts_and_sends_none() {
    crate::mobs::world::with_prepared_test_world(&[], |w, types| {
        let kind = Arc::new(types.types["minecraft:cow"].clone());
        let ticked = |in_love: i32| {
            let mut m = Mob::new(kind.clone(), 0.0);
            m.random = sunrise_core::random::LegacyRandom::new(719);
            m.persistent = true;
            m.extra.in_love = in_love;
            let mut base =
                crate::mobs::living::test_base(&m, 1, crate::mobs::Vec3::new(8.5, 64.0, 8.5));
            let mut synced = MobSyncedWork::for_mob(&m, None);
            synced.set_no_ai(true);
            synced.set_no_gravity(true);
            let (mut level, mut events) = (crate::health::TestLevel::new(0), Vec::new());
            let old_pos = m.server_old().pos;
            assert!(tick(
                &mut MobTurn {
                    mob: &mut m,
                    base: &mut base,
                    synced: &mut synced,
                },
                old_pos,
                w,
                &mut level.level(),
                &mut events
            ));
            assert!(
                !events
                    .iter()
                    .any(|e| matches!(e, MobEvent::ParticleAt { .. })),
                "in love for {in_love}"
            );
            m
        };
        let mut calm = ticked(0);
        let (mut quiet, mut heart) = (ticked(12), ticked(11));
        assert_eq!((quiet.extra.in_love, heart.extra.in_love), (11, 10));
        for _ in 0..3 {
            calm.random.next_gaussian();
        }
        for _ in 0..3 {
            calm.random.next_double();
        }
        let next = heart.random.next_double();
        assert_eq!(next, calm.random.next_double());
        assert_ne!(next, quiet.random.next_double());
    });
}
