"""Ski-Resort-Class."""

import math
from typing import TypedDict


class ResortLocation(TypedDict):
    """Types of the resort location."""

    country: str
    region: str | None


class ClassSkiResort:
    """Represent a skiresort with the importent properties.

    It saves the foundational informations like
    name, country, region name of the api of the neares weather station and so on.
    """

    def __init__(
        self,
        resort_names: dict[str, str],
        resort_location: ResortLocation,
        resort_wayhours: dict[str, float | None],
        resort_pist_kilometer: float | None = None,
        resort_lift_types: list[str] | None = None,
    ) -> None:
        """Constructor."""
        # Needed
        self.resort_name = resort_names["name"]
        self.resort_name_api = resort_names["name_api"]
        self.resort_country = resort_location["country"]
        self.resort_region = resort_location["region"]

        # Nice to have
        self.resort_wayhours_car = resort_wayhours["car"]
        self.resort_wayhours_train = resort_wayhours["train"]

        # Optional
        self.resort_pist_kilometer = resort_pist_kilometer
        self.resort_lift_types = resort_lift_types.copy() if resort_lift_types is not None else []

    def validate_data(self) -> list[str]:
        """Validatition of the skiresort data."""
        errors = []

        # Resort Name
        if not isinstance(self.resort_name, str) or not self.resort_name.strip():
            errors.append("ResortName missing or is invalid.")

        # Resort Country
        if not isinstance(self.resort_country, str) or not self.resort_country.strip():
            errors.append("ResortLand missing or is invalid.")

        # Resort Region
        if not isinstance(self.resort_region, str) or not self.resort_region.strip():
            errors.append("ResortRegion missing or is invalid.")

        # Resort Name API
        if not isinstance(self.resort_name_api, str) or not self.resort_name_api.strip():
            errors.append("ResortNameAPI missing or is invalid.")

        # Resort Wayhours Car
        if self.resort_wayhours_car is not None and (
            isinstance(self.resort_wayhours_car, bool)
            or not isinstance(self.resort_wayhours_car, (int, float))
            or not math.isfinite(self.resort_wayhours_car)
            or self.resort_wayhours_car < 0
        ):
            errors.append("ResortWayhoursCar can't be a negativ number.")

        # Resort Wayhours Train
        if self.resort_wayhours_train is not None and (
            isinstance(self.resort_wayhours_train, bool)
            or not isinstance(self.resort_wayhours_train, (int, float))
            or not math.isfinite(self.resort_wayhours_train)
            or self.resort_wayhours_train < 0
        ):
            errors.append("ResortWayhoursTrain can't be a negativ number.")

        # Resort Pist Kilometer
        if self.resort_pist_kilometer is not None and (
            isinstance(self.resort_pist_kilometer, bool)
            or not isinstance(self.resort_pist_kilometer, (int, float))
            or not math.isfinite(self.resort_pist_kilometer)
            or self.resort_pist_kilometer < 0
        ):
            errors.append("ResortPistKilometer can't be a negativ number.")

        # Resort List Types
        if not isinstance(self.resort_lift_types, list):
            errors.append("ResortLiftTypes must be a list.")
        elif not all(isinstance(lift, str) and lift.strip() for lift in self.resort_lift_types):
            errors.append("ResortLiftTypes has invalid entries in it.")

        return errors

    def __str__(self) -> str:
        """Readable return value."""
        return f"Ski-Resort: {self.resort_name}"
