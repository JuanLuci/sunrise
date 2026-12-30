//! What the command harness (`SUNRISE_COMMAND_SCRIPT`) reads back of the sounds, particles and events sent to the player.
use std::sync::{LazyLock, Mutex, PoisonError};
use sunrise_protocol::ids::play::clientbound as ids;

static ON: LazyLock<bool> =
    LazyLock::new(|| std::env::var_os("SUNRISE_COMMAND_SCRIPT").is_some());
static SENT: Mutex<Vec<Vec<u8>>> = Mutex::new(Vec::new());

pub(super) fn note(body: &[u8]) {
    if !*ON || body.is_empty() || body[0] >= 0x80 {
        return;
    }
    let id = i32::from(body[0]);
    if [
        ids::SOUND,
        ids::SOUND_ENTITY,
        ids::LEVEL_EVENT,
        ids::LEVEL_PARTICLES,
        ids::BLOCK_EVENT,
        ids::ENTITY_EVENT,
    ]
    .contains(&id)
    {
        SENT.lock()
            .unwrap_or_else(PoisonError::into_inner)
            .push(body.to_vec());
    }
}

pub fn take() -> Vec<Vec<u8>> {
    std::mem::take(&mut *SENT.lock().unwrap_or_else(PoisonError::into_inner))
}
