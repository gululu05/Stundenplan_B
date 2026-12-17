"""testfile for the manuel testing of the API location of the resorts."""

from location.geocoding_api import GeocodingAPI
from ski_resort_data.class_ski_resort_database import ClassDatabaseSkiResort

# Datenbank erstellen
database = ClassDatabaseSkiResort()
weahter_location = GeocodingAPI()

"""
#1 CSV-Datei einlesen
try:
    database.load_from_csv("src/ski_resort_data/data_ski_resort.csv")
    print("CSV-Datei erfolgreich eingelesen!")

except FileNotFoundError:
    print("Fehler: CSV-Datei wurde nicht gefunden.")

except ValueError as error:
    print(f"Fehler in den CSV-Daten: {error}")


# Anzahl eingelesener Resorts ausgeben
print(f"\nAnzahl Resorts: {len(database.resorts)}")
"""

"""
#AIP Location Test
testname = "Brunni Holzegg Rotenflue"

resort = database.get_resort(testname)
#Namen des Resorts auslesen
name_api = resort.resort_name_api
name_resort = resort.resort_name
resort_land = resort.resort_country
resort_region = resort.resort_region
coordinates = weahter_location.get_coordinates(name_api,resort_land, resort_region)
print("-------------")
print(f"Resortname: {name_resort}")
print(f"Resort API: {name_api}")
print(f"Resort Region: {resort_region}")
print(coordinates)
print("-----End-----")
"""
