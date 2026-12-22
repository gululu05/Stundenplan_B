"""Ski-Resort-Database-Class."""

import csv
from typing import TypedDict

from .class_ski_resort import ClassSkiResort, ResortLocation


class ResortChanges(TypedDict):
    """Types of the possible resort changes."""

    resort_name: str
    resort_name_api: str
    resort_country: str
    resort_region: str | None
    resort_wayhours_car: float | None
    resort_wayhours_train: float | None
    resort_pist_kilometer: float | None
    resort_lift_types: list[str]


class ResortOptional(TypedDict, total=False):
    """Types of optional resort data."""

    pist_kilometer: float | None
    lift_types: list[str]


class ClassDatabaseSkiResort:
    """Handling of the skiresorts, the reading and the writing from the CSV-dokcument."""

    def __init__(self) -> None:
        """Constructor."""
        self.resorts: list[ClassSkiResort] = []

    def load_from_csv(self, filename: str) -> list[ClassSkiResort]:
        """Loading of the skiresorts from the CSV."""
        resorts = []

        with open(filename, encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, delimiter=";")

            for row in reader:
                resort = ClassSkiResort(
                    resort_names={"name": row["ResortName"], "name_api": row["ResortNameAPI"]},
                    resort_location={
                        "country": row["ResortLand"],
                        "region": row["ResortRegion"] if row["ResortRegion"] else None,
                    },
                    resort_wayhours={
                        "car": float(row["ResortWayhoursCar"]) if row["ResortWayhoursCar"] else None,
                        "train": float(row["ResortWayhoursTrain"]) if row["ResortWayhoursTrain"] else None,
                    },
                    resort_pist_kilometer=float(row["ResortPistKilometer"]) if row.get("ResortPistKilometer") else None,
                    resort_lift_types=row["ResortLiftTypes"].split(",") if row.get("ResortLiftTypes") else [],
                )
                resorts.append(resort)

        self.resorts = resorts
        return self.resorts

    def add_resort(self, resort: ClassSkiResort) -> list[str]:
        """Adding new resorts."""
        errors = resort.validate_data()
        if errors:
            return errors
        self.resorts.append(resort)
        return []

    def save_to_csv(self, filename: str) -> None:
        """Saving the list of skiresorts to the CSV."""
        fieldnames = [
            "ResortName",
            "ResortLand",
            "ResortRegion",
            "ResortNameAPI",
            "ResortWayhoursCar",
            "ResortWayhoursTrain",
            "ResortPistKilometer",
            "ResortLiftTypes",
        ]

        with open(filename, mode="w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames, delimiter=";")

            # writing CSV-Header
            writer.writeheader()

            # write all skiresorts
            for resort in self.resorts:
                writer.writerow(
                    {
                        "ResortName": resort.resort_name,
                        "ResortLand": resort.resort_country,
                        "ResortRegion": resort.resort_region,
                        "ResortNameAPI": resort.resort_name_api,
                        "ResortWayhoursCar": resort.resort_wayhours_car,
                        "ResortWayhoursTrain": resort.resort_wayhours_train,
                        "ResortPistKilometer": resort.resort_pist_kilometer,
                        "ResortLiftTypes": ",".join(resort.resort_lift_types),
                    }
                )

    def get_resort(self, resort_name: str) -> ClassSkiResort | None:
        """Searching a resort."""
        for resort in self.resorts:
            if resort.resort_name.strip().lower() == resort_name.strip().lower():
                return resort

        return None

    def get_all_resorts(self) -> list[ClassSkiResort]:
        """Get all resorts."""
        return self.resorts

    def remove_resort(self, resort_name: str) -> bool:
        """Remove a resort."""
        for resort in self.resorts:
            if resort.resort_name.strip().lower() == resort_name.strip().lower():
                self.resorts.remove(resort)
                return True

        return False

    def update_resort(
        self,
        resort_name: str,
        resort_names: dict[str, str] | None = None,
        resort_location: ResortLocation | None = None,
        resort_wayhours: dict[str, float | None] | None = None,
        resort_optional: ResortOptional | None = None,
    ) -> bool | list[str]:
        """Update the data of a resort."""
        resort = self.get_resort(resort_name)

        if resort is None:
            return False

        # preparing the changes
        changes: ResortChanges = {
            "resort_name": resort.resort_name,
            "resort_name_api": resort.resort_name_api,
            "resort_country": resort.resort_country,
            "resort_region": resort.resort_region,
            "resort_wayhours_car": resort.resort_wayhours_car,
            "resort_wayhours_train": resort.resort_wayhours_train,
            "resort_pist_kilometer": resort.resort_pist_kilometer,
            "resort_lift_types": resort.resort_lift_types.copy(),
        }

        # take over the new value if there is any
        if resort_names is not None:
            changes["resort_name"] = resort_names.get("name", changes["resort_name"])
            changes["resort_name_api"] = resort_names.get("name_api", changes["resort_name_api"])

        if resort_location is not None:
            changes["resort_country"] = resort_location.get("country", changes["resort_country"])
            changes["resort_region"] = resort_location.get("region", changes["resort_region"])

        if resort_wayhours is not None:
            changes["resort_wayhours_car"] = resort_wayhours.get("car", changes["resort_wayhours_car"])
            changes["resort_wayhours_train"] = resort_wayhours.get("train", changes["resort_wayhours_train"])

        if resort_optional is not None:
            changes["resort_pist_kilometer"] = resort_optional.get("pist_kilometer", changes["resort_pist_kilometer"])
            changes["resort_lift_types"] = resort_optional.get("lift_types", changes["resort_lift_types"])

        # create a temporary object for validation
        updated_resort = ClassSkiResort(
            resort_names={"name": changes["resort_name"], "name_api": changes["resort_name_api"]},
            resort_location={"country": changes["resort_country"], "region": changes["resort_region"]},
            resort_wayhours={"car": changes["resort_wayhours_car"], "train": changes["resort_wayhours_train"]},
            resort_pist_kilometer=changes["resort_pist_kilometer"],
            resort_lift_types=changes["resort_lift_types"],
        )

        errors = updated_resort.validate_data()

        if errors:
            return errors

        # change after succsessfull validation
        index = self.resorts.index(resort)
        self.resorts[index] = updated_resort

        return True
