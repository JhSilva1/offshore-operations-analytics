"""Vessel rules. Pure functions, no database."""

VESSEL_STATUSES = ("operating", "standby", "maintenance", "dry_dock", "inactive")
CODE_PATTERN = r"^SIM-[A-Z]{2,6}-\d{2,3}$"  # simulated data only: every code starts with SIM-


def is_active_for(status: str) -> bool:
    """is_active follows the status: only an inactive (laid-up) vessel is not active.
    Nothing is ever deleted (decision D11); a vessel leaves the fleet by becoming inactive."""
    return status != "inactive"
