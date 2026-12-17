"""Tests for the Ski-Resort-Database."""

from pathlib import Path

from src.ski_resort_data.class_ski_resort import ClassSkiResort
from src.ski_resort_data.class_ski_resort_database import ClassDatabaseSkiResort


def create_test_resort() -> ClassSkiResort:
    """creating a valid test-resort."""
    return ClassSkiResort(
        resort_names={
            "name": "Testmountain",
            "name_api": "Testmountain",
        },
        resort_location={
            "country": "CH",
            "region": "Grison",
        },
        resort_wayhours={
            "car": 1.5,
            "train": 2.0,
        },
        resort_pist_kilometer=45.0,
        resort_lift_types=["Gondelbahn", "Sessellift"],
    )


def test_add_resort() -> None:
    """testing the adding of a valid resorts."""
    database = ClassDatabaseSkiResort()
    resort = create_test_resort()

    result = database.add_resort(resort)

    assert result == []
    assert len(database.resorts) == 1
    assert database.resorts[0] is resort


def test_add_invalid_resort() -> None:
    """testing, if a invalid resort-data is rejected."""
    database = ClassDatabaseSkiResort()
    resort = create_test_resort()

    resort.resort_name = ""

    result = database.add_resort(resort)

    assert len(result) > 0
    assert len(database.resorts) == 0


def test_get_resort() -> None:
    """testing the search of a resort."""
    database = ClassDatabaseSkiResort()
    resort = create_test_resort()
    database.add_resort(resort)

    result = database.get_resort("Testmountain")

    assert result is resort


def test_get_resort_case_insensitive() -> None:
    """testing the search case-insensitive."""
    database = ClassDatabaseSkiResort()
    resort = create_test_resort()
    database.add_resort(resort)

    result = database.get_resort("testmountain")

    assert result is resort


def test_get_resort_not_found() -> None:
    """testing the search of a non-existent resort."""
    database = ClassDatabaseSkiResort()

    result = database.get_resort("Unknown")

    assert result is None


def test_get_all_resorts() -> None:
    """testing the call of every resort."""
    database = ClassDatabaseSkiResort()
    resort = create_test_resort()
    database.add_resort(resort)

    result = database.get_all_resorts()

    assert len(result) == 1
    assert result[0] is resort


def test_remove_resort() -> None:
    """testing the removel of a existing resort."""
    database = ClassDatabaseSkiResort()
    database.add_resort(create_test_resort())

    result = database.remove_resort("Testmountain")

    assert result is True
    assert len(database.resorts) == 0


def test_remove_resort_not_found() -> None:
    """testing the removel of a non-existing resort."""
    database = ClassDatabaseSkiResort()

    result = database.remove_resort("Unknown")

    assert result is False


def test_update_resort() -> None:
    """testing the updating of a singular resort-data."""
    database = ClassDatabaseSkiResort()
    database.add_resort(create_test_resort())

    result = database.update_resort(
        resort_name="Testmountain",
        resort_wayhours={"car": 2.5},
        resort_optional={"pist_kilometer": 60.0},
    )

    resort = database.get_resort("Testmountain")

    assert result is True
    assert resort is not None
    assert resort.resort_wayhours_car == 2.5
    assert resort.resort_wayhours_train == 2.0
    assert resort.resort_pist_kilometer == 60.0


def test_update_resort_not_found() -> None:
    """testing the updating of a non-existent resort."""
    database = ClassDatabaseSkiResort()

    result = database.update_resort(
        resort_name="Unknown",
        resort_wayhours={"car": 2.5},
    )

    assert result is False


def test_update_resort_invalid_data() -> None:
    """testing if invalid changes to a resort are rejected."""
    database = ClassDatabaseSkiResort()
    original_resort = create_test_resort()
    database.add_resort(original_resort)

    result = database.update_resort(
        resort_name="Testmountain",
        resort_wayhours={"car": -5.0},
    )

    resort = database.get_resort("Testmountain")

    assert isinstance(result, list)
    assert len(result) > 0
    assert resort is original_resort
    assert resort.resort_wayhours_car == 1.5


def test_save_and_load_csv(tmp_path: Path) -> None:
    """testing the saving and new reading of the CSV-file."""
    database = ClassDatabaseSkiResort()
    database.add_resort(create_test_resort())

    filename = tmp_path / "test_resorts.csv"

    database.save_to_csv(str(filename))

    new_database = ClassDatabaseSkiResort()
    new_database.load_from_csv(str(filename))

    resort = new_database.get_resort("Testmountain")

    assert resort is not None
    assert resort.resort_name == "Testmountain"
    assert resort.resort_country == "CH"
    assert resort.resort_region == "Grison"
    assert resort.resort_wayhours_car == 1.5
    assert resort.resort_wayhours_train == 2.0
    assert resort.resort_pist_kilometer == 45.0
    assert resort.resort_lift_types == ["Gondelbahn", "Sessellift"]
