# Phase 5C · Bengaluru discovery

Verified on 13 December 2026 IST. This is a dated editorial selection. The release status and scheduling window advance with the clock. New releases require review and updates to `apps/api/src/scene_api/season.csv`. OMDb enriches known IMDb IDs and does not discover releases. The carousel prioritizes the featured upcoming film and the most recent 15 days. The wider selection includes the preceding 30 days and three future openings.

## Indian theatrical dates and live results

| India date | Title and release source | IMDb ID | OMDb result |
| --- | --- | --- | --- |
| 20 Nov | [The Hunger Games: Sunrise on the Reaping](https://in.bookmyshow.com/movies/ITNG/the-hunger-games-sunrise-on-the-reaping/ET00496180) | tt32558705 | Metadata and poster |
| 27 Nov | [Hexed](https://in.bookmyshow.com/movies/IND/hexed/ET00504799) | tt38077943 | Metadata and poster |
| 27 Nov | [Gunmaaster G9](https://in.bookmyshow.com/movies/Namsai/gunmaaster-g9/ET00452908) | tt37539573 | Partial metadata, no poster |
| 4 Dec | [Eetha](https://www.youtube.com/watch?v=nCa4BGy3MJ8) | tt38840418 | Metadata and poster |
| 4 Dec | [Vrushakarma](https://in.bookmyshow.com/movies/bengaluru/vrushakarma/et00472260) | tt37524290 | Movie lookup failed. Local data |
| 11 Dec | [Mr Bhaarath](https://in.bookmyshow.com/movies/acha/mr-bhaarath/ET00509728) | tt35063806 | Metadata and poster |
| 11 Dec | [Hubballi Hunters](https://hubballihunters.in/) | tt39392840 | Metadata and poster |
| 11 Dec | [Idupu Kayitham](https://in.bookmyshow.com/movies/shad/idupu-kayitham/ET00526528) | tt33059523 | Metadata and poster |
| 11 Dec | [Pabbar](https://www.nowrunning.com/movie/32860/pabbar/) | tt39287280 | Metadata and poster |
| 17 Dec | [Avengers: Doomsday](https://www.youtube.com/watch?v=7SlptRQ_kPU) | tt21357150 | Metadata and poster |
| 18 Dec | [Dune: Part Three](https://www.youtube.com/watch?v=bqeCyGTVJkM) | tt31378509 | Metadata and poster |
| 24 Dec | [King](https://www.youtube.com/watch?v=Uu2QK9Z9X5E) | tt28228084 | Metadata and poster |

[Disney's film page](https://movies.disney.com/avengers-doomsday) supplies the story and credits. IndiaMarvel confirms English, Hindi, Tamil and Telugu and 17 December in India. The US opening is a day later. The displayed artwork is the OMDb-supplied poster. Unconfirmed runtime is omitted. YouTube oEmbed identified the linked videos for Avengers, Dune and Eetha as IndiaMarvel, Warner Bros. India and Maddock Films respectively. The player loads only on request. Browser tests substitute a player fixture, so playback in a particular region is unverified.

## Reproduction

From the repository root with dependencies and environment configured, run

```bash
docker compose up -d --wait db
(
  cd apps/api
  uv run alembic upgrade head
  uv run python -m scene_api.seed_events
  uv run python -m scene_api.cinema_import season
  uv run python -m scene_api.cinema_import omdb
  uv run python -m scene_api.cinema_import generate
)
npm run dev
```

The server reads the ignored API environment file. The initial live requests returned HTTP 401 with “Invalid API key”. The configured value contained the full example URL. The provider now extracts the key from a recognized OMDb example and sends only the current query to a fixed HTTPS host. An image allowlist also rejected legitimate crop parameters containing commas. After correction the bounded manual run persisted 11 provider records with 10 poster URLs. A missing or broken image falls back to typography. To retry missing records run `cd apps/api && uv run python -m scene_api.cinema_import omdb` from the root. Add `--refresh` only for intentional cache bypass. Default cache age is 30 days, with 50 requests per UTC day. Provider failure leaves prior imports intact. No test requires live OMDb or SMS.

Omit the OMDb step for a local-only season. A fresh offline install has limited metadata and no contemporary poster cache. The old `fixtures` command is for emergency recovery and legacy testing. Existing films and reservations remain stored. Current customer discovery filters the classics out. The administrator can view the entire catalogue. An unrelated manual import needs an Indian date in the curated manifest to join the seasonal collection.

## Coverage and sources

The [District Bengaluru catalogue](https://www.district.in/movies/bengaluru-movie-tickets) informed the date strip, cinema grouping, filters and film-first hierarchy. Scene uses its own identity and inventory. The [OMDb service](https://www.omdbapi.com/) describes [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) content. Keep attribution and review [terms](https://www.omdbapi.com/legal.htm) and underlying artwork rights before redistribution or commercial use. Provider images remain remote. The archival US public-domain posters are optimized copies from Commons for [The General](https://commons.wikimedia.org/wiki/File:The_General_(1926)_-_Movie_Poster_2.png), [Sherlock Jr.](https://commons.wikimedia.org/wiki/File:Sherlock_jr_poster.jpg), [Safety Last!](https://commons.wikimedia.org/wiki/File:Safety_last_poster.jpg), [The Kid](https://commons.wikimedia.org/wiki/File:The_Kid_(1921)_poster.jpg) and [The Gold Rush](https://commons.wikimedia.org/wiki/File:Gold_rush_poster.jpg).

Cinema data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The derived regional extracts in `apps/api/src/scene_api/{bengaluru,cinemas}.json` are supplied under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Preserve attribution and make adapted databases available on the same terms. Bengaluru uses 18 selected named cinema nodes from the [Geofabrik Southern Zone](https://download.geofabrik.de/asia/india/southern-zone.html) December 12 extract. Legacy Mumbai and Delhi nodes came from [BBBike](https://download.bbbike.org/osm/bbbike/). Overpass was unavailable. The import used regional downloads. Reimport with `uv run python -m scene_api.cinema_import osm --file src/scene_api/bengaluru.json` under apps/api. OSM IDs and coordinates identify each venue. Some branches lack street data. A map tag does not verify that a business remains open.

The local run has 18 Bengaluru cinemas and 36 simulated screens with 45, 80, 84 or 117 seats. Three cinemas already existed. Generation inserted 932 seasonal screenings and then zero on immediate repetition. The rolling 168 hours can span parts of eight IST dates. Slots start at 09:00, 13:30, 18:00 and 22:30, subject to release and existing schedules. Unknown runtime reserves four hours plus turnaround. Avengers had 49 shows over four days and Dune had 38 over three. King was outside the week. A database interval check found zero overlaps. Prices, layouts, occupancy and sessions are simulations. Proximity uses a 24 km centre radius including reported uncertainty and rejects accuracy worse than 3 km. This approximates the service area. It is not a municipal boundary or travel distance.

The ten upcoming Bengaluru demos observed were The Midnight Archive, Harbour Frequencies, After Hours Stand-up, Deccan Arena Final, Future of the City, Letters from the Coast, Rain City Sessions, Lakeside Relay, No Notes Allowed and A House of Paper. Separate public links cover [Christmas Wonderland Jungle](https://in.bookmyshow.com/events/christmas-wonderland-jungle-2026/etf6j2k301), [Punit Pania Live](https://in.bookmyshow.com/events/punit-pania-live-in-dharamkot/ET00491677), [Shikari](https://in.bookmyshow.com/plays/shikari/et81i8h3jv), [Raghu Dixit Live](https://in.bookmyshow.com/events/raghu-dixit-live-in-concert/et908p2c6h) and [Bangalore 5K Challenge](https://in.bookmyshow.com/sports/bangalore-5k-challenge-2026/ET00525588). The guide keeps source paths and dates locally and hides entries from the first event day. Verify changes with the seller. Scene has no partnership or inventory for these listings.

## Evidence

The initial provider tests failed on the absent integration, and catalogue tests returned 404 before implementation. The first UI journey lacked the Movies link. Before seat work the backend suite passed 132 tests, the standalone frontend suite passed nine tests, and standard and PostgreSQL browser suites passed 20 and seven journeys. During refinement the sample URL and comma-bearing poster tests both failed before their respective fixes. The operations endpoint first returned 404, and the screening counts test failed with a missing reserved field. Corrected results and the final visual review are in [5D verification](phase-5d-verification.md).

## Editorial poster audit

The twelve seasonal IMDb IDs use a checked-in editorial override manifest at
`apps/api/src/scene_api/movie_artwork.json`. Each entry links to its artwork
source. Images stay on the original CDNs. Rights remain with their owners.
The existing OMDb credit still applies to provider metadata. Scene preserves
the artwork inside 2:3 poster slots and leaves any date printed on the original
artwork intact. The textual release date is the verified Indian date.

Eetha uses the [District theatrical listing](https://www.district.in/movies/eetha-movie-tickets-in-ambur-MV224797).
Vrushakarma and Gunmaaster G9 use their titled release artwork from their respective
[Vrushakarma IMDb listing](https://www.imdb.com/title/tt37524290/) and
[Gunmaaster G9 IMDb listing](https://www.imdb.com/title/tt37539573/).
Hexed uses [Disney's theatrical poster](https://movies.disney.com/Hexed), and
Idupu Kayitham uses the [District theatrical listing](https://www.district.in/movies/idupu-kayitham-movie-tickets-in-tirunelveli-MV239237).
The seven remaining posters loaded and matched their films during the browser audit.

YouTube oEmbed verified the existing IndiaMarvel, Maddock Films and Warner Bros.
India trailer links, plus the newly listed [Vrushakarma trailer](https://www.youtube.com/watch?v=4ssUepEZM9U)
from T-Series Telugu and [Gunmaaster G9 trailer](https://www.youtube.com/watch?v=uwL2o2GnCrg)
from Soham Rockstar Entertainment.

For an already seeded database, run `uv run python -m scene_api.cinema_import editorial`
from `apps/api` to apply the overrides without regenerating any screenings. The
normal season import and OMDb refresh also respect editorial overrides.
