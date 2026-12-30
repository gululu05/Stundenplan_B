"""Module containing the SnowData class."""


class SnowData:
    """Store snowfall measurements for a specific resort."""

    def __init__(
        self,
        resort_name: str,
        previous_night: float | None,
        last_24_hours: float | None,
        last_72_hours: float | None,
        daily_snowfall: dict[str, float | None],
    ) -> None:
        """Initialize snowfall data for a resort."""
        self.resort_name = resort_name
        self.previous_night = previous_night
        self.last_24_hours = last_24_hours
        self.last_72_hours = last_72_hours
        self.daily_snowfall = daily_snowfall

    def to_dict(
        self,
    ) -> dict[str, str | float | dict[str, float | None] | None]:
        """Convert snowfall data into a dictionary representation."""
        return {
            "resort": self.resort_name,
            "previous_night_cm": self.previous_night,
            "last_24_hours_cm": self.last_24_hours,
            "last_72_hours_cm": self.last_72_hours,
            "daily_snowfall_cm": self.daily_snowfall,
        }
