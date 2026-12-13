import { useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { ArrowUpRight, CalendarDays, MapPin } from 'lucide-react';
import { Art, Empty, Failure } from './Ui';
import { EventFilters } from './Filters';
import { Movies } from './Movies';
import { categories, eventTime, useEventsResource, type EventPage, type SceneEvent } from './events';
import { bookingPrice, useBookingClock } from './bookings';

const palette = {
  movie: ['Movies', 'cinema-projector', '#c5aefa'],
  concert: ['Concerts', 'concert-speakers', '#ff795e'],
  comedy: ['Comedy', 'comedy-microphone', '#ffc54a'],
  sports: ['Sports', 'sports-stadium', '#a3ddbc'],
  conference: ['Conferences', 'event-calendar', '#97c8ff'],
  theatre: ['Theatre', 'theatre-masks', '#ffadba'],
};
export function Poster({
  event,
  banner = false,
  portrait = false,
}: {
  event: SceneEvent;
  banner?: boolean;
  portrait?: boolean;
}) {
  const [failed, set] = useState('');
  const source = (banner && event.banner_url) || event.poster_url || event.banner_url;
  return (
    <div aria-hidden className={'poster ' + (portrait ? 'portrait' : '')}>
      <img
        alt=""
        className="photo"
        loading={banner ? 'eager' : 'lazy'}
        fetchPriority={banner ? 'high' : 'auto'}
        decoding="async"
        src={source && source !== failed ? source : '/art/' + event.category + '.svg'}
        onError={() => set(source || '')}
      />
    </div>
  );
}
export function Availability({ event }: { event: SceneEvent }) {
  return (
    <span className={event.available_seats ? 'available' : 'sold'}>
      {event.available_seats ? event.available_seats + ' seats available' : 'Sold out'}
    </span>
  );
}
export function Context({ event }: { event: SceneEvent }) {
  return (
    <>
      <p className="row">
        <MapPin size={18} />
        {event.venue}, {event.city}
      </p>
      <time className="row" dateTime={event.starts_at}>
        <CalendarDays size={18} />
        {eventTime.format(new Date(event.starts_at))} IST
      </time>
    </>
  );
}
export function EventCatalogue({
  token,
  city,
  locked,
  onUnauthorized,
}: {
  token: string;
  city: string;
  locked: boolean;
  onUnauthorized: () => void;
}) {
  const now = useBookingClock();
  const { pathname, search } = useLocation();
  const [params, update] = useSearchParams();
  const offset = Math.min(1000000, Math.max(0, Number.parseInt(params.get('offset') || '0') || 0));
  const filters = new URLSearchParams();
  for (const key of [
    'name',
    'category',
    'city',
    'venue',
    'from_date',
    'to_date',
    'min_price',
    'max_price',
  ])
    if (params.get(key)) filters.set(key, params.get(key)!);
  const movies = pathname === '/movies';
  if (movies) filters.delete('category');

  if (locked) filters.delete('city');
  const query = new URLSearchParams(filters);
  query.set('exclude_screenings', 'true');
  if (city && !query.has('city')) query.set('city', city);
  if (movies) query.set('category', 'movie');
  const [version, retry] = useState(0);
  const result = useEventsResource<EventPage>(
    `/events/search?limit=12&offset=${offset}&${query}`,
    token,
    version,
    onUnauthorized,
  );
  const home = pathname === '/' && !offset && !filters.size;
  const featured =
    home && result?.data?.items.find((e) => e.available_seats && Date.parse(e.starts_at) > now);
  const state = { back: pathname + search };
  return (
    <div className={movies ? 'discover movieLibrary' : 'discover'}>
      <div className="toolbar">
        <h2>
          {movies ? 'Movies' : home ? 'Discover' : pathname === '/search' ? 'Search' : 'All events'}
        </h2>
        {!movies && (
          <EventFilters
            query={filters.toString()}
            onApply={(value) => update(value)}
            movies={movies}
            city={locked ? city : ''}
          />
        )}
      </div>
      {(home || movies || !!filters.get('name')) && (
        <Movies
          term={home || movies ? undefined : filters.get('name') || ''}
          token={token}
          city={city}
          home={home}
          onUnauthorized={onUnauthorized}
        />
      )}
      {home && city === 'Bengaluru' && <CityGuide now={now} />}
      {featured && (
        <section className="hero eventHero">
          <div className="heroCopy">
            <p className="kicker">In the spotlight · {featured.category}</p>
            <h3>{featured.name}</h3>
            <Context event={featured} />
            <div className="row mt-5">
              <Link className="btn" state={state} to={'/events/' + featured.id}>
                View event <ArrowUpRight size={19} />
              </Link>
              <strong>{bookingPrice(featured.ticket_price)}</strong>
            </div>
            {featured.is_simulated && <p className="note mt-3">Simulated event</p>}
          </div>
          <Poster event={featured} banner />
        </section>
      )}
      {!movies && pathname !== '/search' && (
        <nav className="genres" aria-label="Categories">
          {categories.map((c) => (
            <Link key={c} to={c === 'movie' ? '/movies' : '/events?category=' + c}>
              <Art name={palette[c][1]} size={54} />
              {palette[c][0]}
            </Link>
          ))}
        </nav>
      )}
      {!result && (
        <div aria-label="Loading events" role="status" className="cards">
          {[1, 2, 3].map((i) => (
            <div key={i} className="skeleton" />
          ))}
        </div>
      )}
      {result?.error && <Failure error={result.error} retry={() => retry(version + 1)} />}
      {result?.data && (!movies || !locked) && (
        <>
          <div className="row justify-between">
            <h3>
              {home
                ? 'Experiences in ' + (city || 'all cities')
                : movies
                  ? 'On the big screen'
                  : 'Upcoming events'}
            </h3>
            <span className="note" aria-live="polite">
              {result.data.total} {result.data.total === 1 ? 'result' : 'results'} · Demo catalogue
            </span>
          </div>
          {!result.data.items.length ? (
            <Empty art="retro-search-spotlight" text="No events match your filters.">
              <Link className="btn" to="/">
                Discover events
              </Link>
            </Empty>
          ) : (
            <ul className={'cards ' + (movies ? 'cinema' : '')}>
              {result.data.items.map((event) => {
                const url = '/events/' + event.id;
                return (
                  <li key={event.id}>
                    <Poster event={event} portrait={movies} />
                    <p className="kicker">
                      {event.category}
                      {event.is_simulated && ' · Simulated'}
                    </p>
                    <h3>
                      <Link to={url} state={state}>
                        {event.name}
                      </Link>
                    </h3>
                    <Context event={event} />
                    <div className="row justify-between">
                      <strong>{bookingPrice(event.ticket_price)}</strong>
                      <Availability event={event} />
                    </div>
                    {event.available_seats && Date.parse(event.starts_at) > now ? (
                      <Link to={url} state={state} className="outlineBtn">
                        Book <ArrowUpRight size={16} />
                      </Link>
                    ) : (
                      <button className="outlineBtn" disabled>
                        Book
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          <Pagination
            offset={offset}
            size={12}
            total={result.data.total}
            onPage={(next) => {
              filters.set('offset', String(next));
              update(filters);
            }}
          />
        </>
      )}
    </div>
  );
}
export function Pagination({
  offset,
  size,
  total,
  onPage,
}: {
  offset: number;
  size: number;
  total: number;
  onPage: (offset: number) => void;
}) {
  if (total <= size && offset === 0) return null;
  return (
    <nav aria-label="Event pages" className="my-5 flex flex-wrap items-center gap-3">
      <button className="outlineBtn" disabled={!offset} onClick={() => onPage(offset - size)}>
        Previous
      </button>
      <span>
        {total ? Math.min(offset + 1, total) : 0}–{Math.min(offset + size, total)} of {total}
      </span>
      <button
        className="outlineBtn"
        disabled={offset + size >= total}
        onClick={() => onPage(offset + size)}
      >
        Next
      </button>
    </nav>
  );
}

const listings = [
  [
    '2026-12-27',
    'Running',
    'Bangalore 5K Challenge',
    'Decathlon Sports, Anubhava',
    'sports/bangalore-5k-challenge-2026/ET00525588',
  ],
  [
    '2026-12-24',
    'Music festival',
    'Christmas Wonderland Jungle',
    'BudBee Restobar 104',
    'events/christmas-wonderland-jungle-2026/etf6j2k301',
  ],
  [
    '2026-12-26',
    'Comedy',
    'Punit Pania Live',
    'Bangalore International Centre',
    'events/punit-pania-live-in-dharamkot/ET00491677',
  ],
  ['2026-12-26', 'Theatre', 'Shikari', 'Chowdiah Memorial Hall', 'plays/shikari/et81i8h3jv'],
  [
    '2026-12-27',
    'Concert',
    'Raghu Dixit Live',
    'Ranch, Big Banyan Vineyard & Resort',
    'events/raghu-dixit-live-in-concert/et908p2c6h',
  ],
];
function CityGuide({ now }: { now: number }) {
  const next = listings
    .slice()
    .sort(([a], [b]) => a.localeCompare(b))
    .filter(([day]) => Date.parse(day + 'T00:00:00+05:30') > now);
  if (!next.length) return null;
  return (
    <section className="stack guide">
      <h3>Bengaluru · Weekend picks</h3>
      <p className="note">External events on BookMyShow · Check dates and tickets with the seller</p>
      <div className="cards">
        {next.map(([day, kind, name, venue, path]) => (
          <a key={path} target="_blank" rel="noreferrer" href={'https://in.bookmyshow.com/' + path}>
            <p className="kicker">
              {day.slice(-2)} Dec · {kind}
            </p>
            <h3>{name} ↗</h3>
            <small>{venue}</small>
          </a>
        ))}
      </div>
    </section>
  );
}
