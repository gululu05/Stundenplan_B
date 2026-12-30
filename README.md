# StundenplanB

## Project Description

Our app aims to help school and university students decide whether a day on the slopes is worth missing classes for.

To do this, the app uses a weather API to retrieve the forecast for the following day, as well as snowfall amounts from the previous night or the past few days. It then compares this information with the user's personal timetable.

Users can specify how important each subject is to them and whether the lessons are recorded or can be made up in other ways.

Based on this information, the app evaluates the snow conditions and academic commitments. It then calculates **whether skipping classes for a day of skiing is worth it** and provides a recommendation.

## Planned Features

- **Weather Data via API:** Retrieve the weather forecast for the following day.
- **Snow Conditions:** Analyze snowfall amounts from the previous night and recent days.
- **Ski Resort Selection:** Choose a preferred ski resort.
- **Timetable:** Create and manage a personal class schedule.
- **Individual Subject Ratings:** Assign importance levels to individual subjects.
- **Recorded Lessons:** Consider whether missed lessons can be caught up on.
- **Personalized Recommendation:** Weigh snow conditions against academic commitments.

## How It Works

1. **Select a Ski Resort:** The user chooses a ski resort.
2. **Retrieve Weather Data:** The app obtains weather forecasts and snowfall data.
3. **Check the Timetable:** The app identifies which classes would be missed.
4. **Evaluate Subjects:** Subject importance and options for catching up on missed material are taken into account.
5. **Calculate a Recommendation:** The app evaluates whether taking a day off to ski is worthwhile.

## Tech Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.12 slim|
| Package Management | pip / requirements.txt |
| Weather API | Open-Meteo |
| Configuration | Environment variables (.env) |
| Containerization | Docker (set up) |
| Version Control | Git & GitHub |
| Development Environment | VS Code / Neovim |

## Installation and Setup

The project is still under development. The following steps set up the Python development environment. The application may not yet be fully functional.

### Prerequisites

- Git
- Python (planned version: 3.14)

### Installation

1. Clone the repository and navigate to the project directory in your terminal.
2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   python -m pip install -r requirements.txt
   python -m pip install -r requirements-dev.txt
   ```

4. Set up environment variables if needed:

   ```bash
   cp .env.example .env
   ```

   Required API keys will be added to `.env` later. The `.env` file must not be committed to the repository.

### Application Configuration

The application uses environment variables to centrally manage API endpoints and ski resort settings.
The configuration is loaded from the .env file using python-dotenv.

Environment Variables:

| Variable | Required | Default Value | Description |
|---|---|---|---|
| WEATHER_API_URL | No | https://api.open-meteo.com/v1/forecast | URL of the Open-Meteo weather API |
| GEOCODING_API_URL | No | https://geocoding-api.open-meteo.com/v1/search | URL of the Open-Meteo geocoding API |
| SKI_RESORT_NAME | No | None | Optional default ski resort name

All variables are optional. If no API URL is provided, the application uses the default Open-Meteo endpoints.
The application does not require an API key for the currently used Open-Meteo endpoints.

Configuration Files:
1. .env: Contains local environment variables and must not be committed to Git.
2. .env.example: Provides an example configuration for other developers.
3. src/config.py: Loads and provides the central application configuration.

To change the configuration, edit the corresponding values in the local .env file.

### Run the Application

Start the web application from the project root (with the virtual environment activated):

```bash
python src/main.py
```

Then open <http://127.0.0.1:8000> in the browser.

1. Add your lessons in **Stundenplan** (subject, date, time, exam yes/no).
2. Rate each subject in **Fächer bewerten** (importance 1–5, recorded, can be made up).
3. Choose a ski resort and click **Berechnen** to get the recommendation for tomorrow.

Timetable and ratings are stored in `data/stundenplanb.db` (created automatically).

Optional environment variables:

| Variable | Default | Description |
|---|---|---|
| `HOST` | `127.0.0.1` | Address the server listens on |
| `PORT` | `8000` | Port of the web server |

The interactive API documentation is available at <http://127.0.0.1:8000/docs>.

### Run with Docker

```bash
docker compose up --build
```

The application is then available at <http://localhost:8000>. The database is kept in the local `data/` folder.

### Run the Checks

```bash
ruff check --fix .
ruff format .
mypy
pytest
```

## Development Process and Community Rules

- `main`: Stable main branch.
- `feature/*`: Branches for developing new features.
- `fix/*`: Branches for fixing bugs.

Changes are developed in separate branches and integrated through pull requests. Before merging, changes should be reviewed by another team member.

## Repository Structure

```text
.
├── config.ini              # Application configuration
├── docker-compose.yml      # Docker Compose configuration
├── Dockerfile              # Docker image definition
├── .dockerignore           # Files excluded from Docker builds
├── docs/
│   ├── architecture.md     # Architecture documentation
│   └── retro.md            # Retrospectives
├── .env.example            # Example environment variables
├── .gitignore              # Files excluded from Git
├── README.md               # Project documentation
├── requirements-dev.txt    # Development dependencies
├── requirements.txt        # Python dependencies
├── src/
│   ├── main.py             # Application entry point (starts the web server)
│   ├── config.py           # Configuration
│   ├── database.py         # SQLite database access
│   ├── models.py           # Shared data models
│   ├── location/           # Geocoding API
│   ├── weather/            # Weather forecast API
│   ├── snow_conditions/    # Snowfall API and snow rating
│   ├── ski_resort_data/    # Ski resort list (CSV)
│   ├── timetable/          # Personal timetable
│   ├── recommendation/     # Recommendation engine
│   └── webapp/             # FastAPI web interface and integration service
└── tests/                  # Unit and integration tests
```

## Architecture

The software architecture will be documented as the project progresses: [Architecture Documentation](docs/architecture.md).
