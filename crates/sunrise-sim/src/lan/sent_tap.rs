//! What the command harness (`SUNRISE_COMMAND_SCRIPT`) reads back of the sounds, particles and events sent to the player.
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{LazyLock, Mutex, PoisonError};
use sunrise_protocol::ids::play::clientbound as ids;
use sunrise_protocol::packets::play::Serverbound as S;

static ON: LazyLock<bool> = LazyLock::new(|| std::env::var_os("SUNRISE_COMMAND_SCRIPT").is_some());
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
        ids::ANIMATE,
        ids::BLOCK_DESTRUCTION,
        ids::CONTAINER_CLOSE,
        ids::CONTAINER_SET_DATA,
        ids::DAMAGE_EVENT,
        ids::EXPLODE,
        ids::HURT_ANIMATION,
        ids::OPEN_SCREEN,
        ids::PLAYER_COMBAT_KILL,
        ids::REMOVE_MOB_EFFECT,
        ids::SET_EXPERIENCE,
        ids::SET_HEALTH,
        ids::SYSTEM_CHAT,
        ids::TAKE_ITEM_ENTITY,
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

static SCRIPTED: AtomicBool = AtomicBool::new(false);

/// From here on the script moves the player: what the game's own client says of its place is dropped.
pub fn script_moves() {
    SCRIPTED.store(true, Ordering::Relaxed);
}

pub(super) fn drops(packet: &S) -> bool {
    SCRIPTED.load(Ordering::Relaxed)
        && matches!(
            packet,
            S::AcceptTeleportation(_)
                | S::MovePlayerPos(_)
                | S::MovePlayerPosRot(_)
                | S::MovePlayerRot(_)
                | S::MovePlayerStatus(_)
                | S::MoveVehicle(_)
                | S::PaddleBoat(_)
                | S::PlayerInput(_)
                | S::PlayerCommand(_)
                | S::ClientTickEnd(_)
        )
}
