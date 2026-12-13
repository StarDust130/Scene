import argparse
import json
from pathlib import Path

from sqlalchemy.orm import Session

from .catalogue import (
    fetch_movie,
    fixtures,
    generate,
    import_cinemas,
    refresh_editorial_details,
    releases,
    season,
)
from .config import get_settings
from .db.engine import create_db_engine
from .providers import ProviderError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["season", "fixtures", "omdb", "generate", "osm", "editorial"]
    )
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    settings = get_settings()
    with Session(create_db_engine(settings.effective_database_url)) as session:
        match args.action:
            case "season":
                season(session)
            case "editorial":
                refresh_editorial_details(session)
            case "fixtures":
                fixtures(session)
            case "omdb":
                for row in releases():
                    try:
                        print(
                            fetch_movie(session, settings, row["id"], True, args.refresh)["title"]
                        )
                    except ProviderError as error:
                        print(error)
                        if str(error) not in ("Movie not found", "Movie lookup failed"):
                            break
            case "generate":
                print("Created screenings", generate(session))
            case "osm":
                if not args.file or args.file.stat().st_size > 1000000:
                    parser.error("Provide a regional JSON file up to 1 MB")
                import_cinemas(session, json.loads(args.file.read_text()))


if __name__ == "__main__":
    main()
