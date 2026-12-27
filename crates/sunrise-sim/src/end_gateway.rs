//! Where an End gateway's traveller lands (`TheEndGatewayBlockEntity.getPortalPosition`).
use sunrise_core::geometry::Vec3;

/// The bottom centre of a block (`Vec3.atBottomCenterOf`): where a traveller
/// lands at a gateway's exit.
pub fn bottom_center(p: [i32; 3]) -> Vec3 {
    Vec3::new(
        f64::from(p[0]) + 0.5,
        f64::from(p[1]),
        f64::from(p[2]) + 0.5,
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_traveller_lands_at_the_bottom_centre_of_the_exit() {
        // TheEndGatewayBlockEntity.getPortalPosition: the exit's bottom
        // centre, the same spot the player arrives at.
        assert_eq!(bottom_center([8, 100, 0]), Vec3::new(8.5, 100.0, 0.5));
    }
}
