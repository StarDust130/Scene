import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Play, ArrowUpRight, ChevronLeft, ChevronRight } from 'lucide-react';
import { bookingPrice, useBookingClock } from './bookings';
import { useEventsResource } from './events';
import { Dialog, Failure, Empty } from './Ui';
import { distance, type Point, type Movie, type Collection, type Show } from './cinema';

export function Credits() {
  return (
    <p className="note">
      Data credits ·{' '}
      <a className="underline" href="https://www.openstreetmap.org/copyright">
        © OpenStreetMap contributors · ODbL
      </a>{' '}
      · Film data{' '}
      <a className="underline" href="https://www.omdbapi.com/">
        OMDb · CC BY-NC 4.0
      </a>
    </p>
  );
}

export function Cover({
  movie,
  priority = false,
}: {
  movie: Pick<Movie, 'title' | 'poster'>;
  priority?: boolean;
}) {
  const [failed, set] = useState('');
  return movie.poster && failed !== movie.poster ? (
    <img
      className="filmCover"
      alt=""
      width="380"
      height="570"
      loading={priority ? 'eager' : 'lazy'}
      fetchPriority={priority ? 'high' : 'auto'}
      decoding="async"
      referrerPolicy="no-referrer"
      src={movie.poster}
      onError={() => set(movie.poster!)}
    />
  ) : (
    <div aria-hidden className="filmCover typeCover">
      <span className="kicker">Scene / Cinema</span>
      <strong>{movie.title}</strong>
      <small>Artwork unavailable</small>
    </div>
  );
}
function Facts({ movie: m }: { movie: Movie }) {
  return (
    <p>
      {[
        m.india ? local(m.india, { day: 'numeric', month: 'short', year: 'numeric' }) : m.year,
        m.genre,
        m.runtime && m.runtime + ' min',
        m.language,
        m.rating && 'IMDb ' + m.rating,
      ]
        .filter(Boolean)
        .join(' · ')}
    </p>
  );
}
function Trailer({ movie }: { movie: Movie }) {
  const [open, set] = useState(false);
  const [loaded, ready] = useState(false);
  if (!movie.trailer) return null;
  return (
    <>
      <button className="outlineBtn" onClick={() => set(true)}>
        <Play size={16} />
        Watch trailer
      </button>
      {open && (
        <Dialog
          title={movie.title + ' · Trailer'}
          close={() => {
            set(false);
            ready(false);
          }}
        >
          {!loaded && <p role="status">Loading trailer…</p>}
          {!loaded && (
            <img
              alt=""
              className="mx-auto w-32"
              src={'https://i.ytimg.com/vi/' + movie.trailer + '/hqdefault.jpg'}
            />
          )}
          <iframe
            className="w-full aspect-video"
            title={movie.title + ' trailer'}
            src={'https://www.youtube-nocookie.com/embed/' + movie.trailer}
            allowFullScreen
            onLoad={() => ready(true)}
          />
          <a
            className="underline inline-block mt-4"
            target="_blank"
            rel="noreferrer"
            href={'https://www.youtube.com/watch?v=' + movie.trailer}
          >
            Can’t play here? Open on YouTube ↗
          </a>
        </Dialog>
      )}
    </>
  );
}
const date = (s: string) => new Date(Date.parse(s) + 19800000).toISOString().slice(0, 10);
const local = (s: string, options: Intl.DateTimeFormatOptions) =>
  new Date(s).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', ...options });
function Times({
  data,
  shows,
  point,
  city,
  movie,
}: {
  movie: Movie;
  data: Collection;
  shows: Show[];
  point?: Point;
  city: string;
}) {
  const [day, pick] = useState('');
  const [name, search] = useState('');
  const [near, sort] = useState(true);
  const [period, setPeriod] = useState(''),
    [max, setMax] = useState(''),
    [lang, setLang] = useState('');
  const periods = ['Morning', 'Afternoon', 'Evening', 'Night'];
  function suitable(s: Show) {
    const hour = new Date(Date.parse(s.starts_at) + 19800000).getUTCHours();
    return (
      (!period || period === periods[hour < 12 ? 0 : hour < 17 ? 1 : hour < 21 ? 2 : 3]) &&
      (!max || Number(s.ticket_price) <= Number(max)) &&
      (!lang || s.language === lang)
    );
  }
  const languages = [...new Set(shows.map((s) => s.language))];
  const actual = [...new Set(shows.map((s) => date(s.starts_at)))];
  const days =
    movie.india && actual.length
      ? [
          ...new Set([
            ...Array.from({ length: 7 }, (_, i) =>
              new Date(Date.parse(actual[0]) + i * 86400000).toISOString().slice(0, 10),
            ),
            ...actual,
          ]),
        ]
      : actual;
  const selected = actual.includes(day) ? day : actual[0];
  const venues = data.cinemas
    .filter((c) => c.name.toLowerCase().includes(name.trim().toLowerCase()))
    .map((c) => {
      const screens = data.screens.filter((s) => s.cinema_id === c.id);
      const times = shows.filter(
        (s) =>
          suitable(s) &&
          date(s.starts_at) === selected &&
          screens.some((screen) => screen.id === s.screen_id),
      );
      const km =
        point && c.lat != null && c.lon != null
          ? distance(point, { lat: c.lat, lon: c.lon })
          : undefined;
      return { c, times, km };
    })
    .filter((v) => v.times.length)
    .sort((a, b) => (near ? (a.km ?? Infinity) - (b.km ?? Infinity) : 0));
  return (
    <section id="showtimes" className="stack">
      <div className="row justify-between">
        <div className="row showTitle">
          <Cover movie={movie} />
          <div>
            <p className="kicker">{movie.title}</p>
            <h2>Showtimes</h2>
          </div>
        </div>
        <strong>{city || 'All cities'} · IST</strong>
      </div>
      <p className="note">
        Demo screenings · <span className="available">Available</span> ·{' '}
        <span className="limited">Limited (20% or fewer)</span> · Sold out
      </p>
      <div className="row days">
        {days.map((d) => (
          <button
            className="outlineBtn"
            aria-label={'Showtimes for day of ' + d}
            disabled={!actual.includes(d)}
            aria-pressed={d === selected}
            onClick={() => pick(d)}
            key={d}
          >
            {local(d, { weekday: 'short', day: 'numeric', month: 'short' })}
          </button>
        ))}
      </div>
      <div className="row">
        <input
          className="max-w-sm"
          aria-label="Cinema search"
          placeholder="Find a cinema"
          type="search"
          value={name}
          onChange={(e) => search(e.target.value)}
        />
        <select
          className="w-auto"
          aria-label="Time of day"
          value={period}
          onChange={(e) => setPeriod(e.target.value)}
        >
          <option value="">Any time</option>
          {periods.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <select
          className="w-auto"
          aria-label="Price ceiling"
          value={max}
          onChange={(e) => setMax(e.target.value)}
        >
          <option value="">Any price</option>
          {[200, 300, 400].map((v) => (
            <option key={v} value={v}>
              Up to ₹{v}
            </option>
          ))}
        </select>
        {languages.length > 1 && (
          <select
            className="w-auto"
            aria-label="Screening language"
            value={lang}
            onChange={(e) => setLang(e.target.value)}
          >
            <option value="">All languages</option>
            {languages.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        )}
        {point && (
          <button className="outlineBtn" aria-pressed={near} onClick={() => sort(!near)}>
            Nearest first
          </button>
        )}
      </div>
      {!venues.length && <p>No screenings here. Try another date or filter.</p>}
      {venues.map(({ c, times, km }) => (
        <article className="venueLine" key={c.id}>
          <div>
            <h3>{c.name}</h3>
            <p className="note">
              {[
                c.address,
                c.city,
                c.source === 'Fictional' ? 'Fictional cinema' : null,
                km != null ? km.toFixed(1) + ' km straight-line' : null,
              ]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
          <div className="row">
            {times.map((t) => {
              const time = local(t.starts_at, { hour: 'numeric', minute: '2-digit' });
              const body = (
                <>
                  <strong>
                    {time} · {bookingPrice(t.ticket_price)}
                  </strong>
                  <span>
                    {t.screen} · {t.language} · {t.presentation}
                  </span>
                  <small>{t.available_seats ? t.available_seats + ' available' : 'Sold out'}</small>
                </>
              );
              return t.available_seats ? (
                <Link
                  key={t.id}
                  className={t.available_seats <= t.capacity * 0.2 ? 'slot limited' : 'slot'}
                  state={{ back: '/movies/' + t.movie_id }}
                  aria-label={
                    'Show at ' +
                    time +
                    ' ' +
                    c.name +
                    ' ' +
                    t.screen +
                    ' ' +
                    t.language +
                    ' ' +
                    bookingPrice(t.ticket_price) +
                    ' ' +
                    t.available_seats +
                    ' available'
                  }
                  to={'/events/' + t.id}
                >
                  {body}
                </Link>
              ) : (
                <button className="slot" disabled key={t.id}>
                  {body}
                </button>
              );
            })}
          </div>
        </article>
      ))}
    </section>
  );
}
function Film({
  data,
  movie: m,
  point,
  city,
}: {
  movie: Movie;
  data: Collection;
  point?: Point;
  city: string;
}) {
  const now = useBookingClock();
  const shows = data.shows.filter((s) => s.movie_id === m.id && Date.parse(s.starts_at) > now);
  return (
    <div className="stack">
      <Link to="/movies">← All movies</Link>
      <article className="filmHero" style={backdrop(m)}>
        <Cover movie={m} />
        <div className="stack">
          <p className="kicker">
            {m.india && m.india > date(new Date(now).toISOString()) ? 'Upcoming' : 'Scene selection'}{' '}
            {m.certificate}
          </p>
          <h1>{m.title}</h1>
          <Facts movie={m} />
          {m.india && m.india > date(new Date(now).toISOString()) && shows.length > 0 && (
            <p className="note">
              Simulated advance bookings · Opens {local(m.india, { day: 'numeric', month: 'long' })}
            </p>
          )}
          <div className="row">
            <a href="#showtimes" className="btn">
              Find showtimes
            </a>
            <Trailer movie={m} />
          </div>
          {m.plot && <p>{m.plot}</p>}
          <dl>
            {Object.entries({
              'Directed by': m.director,
              Writer: m.writer,
              Released: m.released,
              Country: m.country,
              'IMDb votes': m.votes,
              'Rotten Tomatoes': m.tomatoes,
              Metacritic: m.metascore,
              Awards: m.awards,
              'Historical box office': m.box_office,
            })
              .filter(([, v]) => v)
              .map(([label, value]) => (
                <div className="row" key={label}>
                  <dt className="note">{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
          </dl>
        </div>
      </article>
      {m.actors && (
        <section>
          <h3>Cast</h3>
          <ul className="cast">
            {m.actors.split(', ').map((a, i) => (
              <li key={i}>
                <span>
                  {a
                    .split(' ')
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join('')}
                </span>
                {a}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Times movie={m} city={city} data={data} shows={shows} point={point} />
      {m.poster_source && (
        <a className="note underline" href={m.poster_source} target="_blank" rel="noreferrer">
          Theatrical artwork source
        </a>
      )}
      <Credits />
    </div>
  );
}
function backdrop(m: Movie) {
  return {
    backgroundImage: m.poster
      ? 'linear-gradient(90deg,#101314fa 5%,#111515e0 49%,#11151566),url("' + m.poster + '")'
      : undefined,
  };
}
function Carousel({ films }: { films: Movie[] }) {
  const [index, move] = useState(0);
  const feature = films[index % films.length];
  const now = useBookingClock();
  if (!feature) return null;
  return (
    <section
      className="filmHero feature"
      aria-label="Featured movies"
      aria-roledescription="carousel"
      style={backdrop(feature)}
    >
      <div className="stack">
        <p className="kicker">
          {feature.india && feature.india > date(new Date(now).toISOString())
            ? 'Coming soon'
            : 'Now showing'}{' '}
          · Bengaluru
        </p>
        <h2 aria-live="polite">{feature.title}</h2>
        <Facts movie={feature} />
        {feature.plot && <p className="synopsis">{feature.plot}</p>}
        <div className="row">
          <Link className="btn" to={'/movies/' + feature.id}>
            Explore film <ArrowUpRight size={17} />
          </Link>
          <Trailer key={feature.id} movie={feature} />
        </div>
        <div className="row dots">
          <button
            className="icon"
            aria-label="Previous feature"
            onClick={() => move((index + films.length - 1) % films.length)}
          >
            <ChevronLeft />
          </button>
          {films.map((m, i) => (
            <button
              aria-label={'Feature ' + m.title}
              key={m.id}
              aria-pressed={i === index}
              onClick={() => move(i)}
            />
          ))}
          <button
            className="icon"
            aria-label="Next feature"
            onClick={() => move((index + 1) % films.length)}
          >
            <ChevronRight />
          </button>
        </div>
      </div>
      <Cover key={feature.id} movie={feature} />
    </section>
  );
}
function Library({ data, home, term }: { data: Collection; home: boolean; term?: string }) {
  const clock = useBookingClock();
  const today = date(new Date(clock).toISOString());
  const [order, setOrder] = useState('');

  const [genre, setGenre] = useState(''),
    [language, setLanguage] = useState(''),
    [q, search] = useState('');
  const choices = (key: 'genre' | 'language', value: Movie) =>
    value[key]?.split(',').map((t) => t.trim()) || [];
  const filters = (key: 'genre' | 'language', value: string, set: (v: string) => void) => (
    <select aria-label={key} value={value} onChange={(e) => set(e.target.value)}>
      <option value="">All {key}s</option>
      {[...new Set(data.movies.flatMap((m) => choices(key, m)))].sort().map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
  const matches = data.movies.filter(
    (m) =>
      (!language || choices('language', m).includes(language)) &&
      (!genre || choices('genre', m).includes(genre)) &&
      m.title.toLowerCase().includes((term ?? q).trim().toLowerCase()),
  );
  const modern = data.movies.some((m) => m.india);
  const priority = (m: Movie) =>
    m.india && m.india > today
      ? m.id === 'tt21357150'
        ? 4
        : 2
      : m.india && Date.parse(today) - Date.parse(m.india) <= 15 * 86400000
        ? 3
        : 1;
  const feature = [...matches]
    .sort((a, b) => priority(b) - priority(a) || Number(!!b.poster) - Number(!!a.poster))
    .slice(0, 5);
  const groups = modern
    ? ([
        ['Recently released', matches.filter((m) => m.india && m.india <= today)],
        ['Upcoming releases', matches.filter((m) => m.india && m.india > today)],
      ] as const)
    : ([['Curated cinema', matches]] as const);
  if (term !== undefined && (!term || !matches.length)) return null;
  return (
    <section className="stack collection">
      {home && feature.length > 0 && <Carousel films={feature} />}
      {!home && term === undefined && (
        <div className="filmFilters">
          <input
            type="search"
            placeholder="Search movies"
            aria-label="Search movies"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
          {filters('genre', genre, setGenre)}
          {filters('language', language, setLanguage)}
          <select aria-label="Sort movies" value={order} onChange={(e) => setOrder(e.target.value)}>
            <option value="">Release date</option>
            <option value="title">Title A–Z</option>
          </select>
        </div>
      )}
      {!matches.length && <Empty art="retro-search-spotlight" text="No matching movies" />}
      {groups.map(
        ([heading, list]) =>
          list.length > 0 && (
            <section key={heading} className="stack">
              <div className="row justify-between">
                <h3>{heading}</h3>
                {home && heading === groups[0][0] && <Link to="/movies">All movies ↗</Link>}
              </div>
              <div className={'filmGrid ' + (home ? 'rail' : '')}>
                {[...list]
                  .sort((a, b) =>
                    order
                      ? a.title.localeCompare(b.title)
                      : heading === 'Upcoming releases'
                        ? a.india!.localeCompare(b.india!)
                        : 0,
                  )
                  .map((m, index) => {
                    const available = data.shows.some(
                      (s) => s.movie_id === m.id && s.available_seats && Date.parse(s.starts_at) > clock,
                    );
                    return (
                      <Link key={m.id} to={'/movies/' + m.id}>
                        <Cover movie={m} priority={home && heading === groups[0][0] && index < 5} />
                        <h3>{m.title}</h3>
                        <p>
                          {m.language?.split(',')[0]} · {m.genre?.split(',')[0] || m.year}
                        </p>
                        <small>
                          {m.india && m.india > today
                            ? local(m.india, { day: 'numeric', month: 'short' }) +
                              (available ? ' · Demo advance booking' : '')
                            : available
                              ? 'Demo screenings'
                              : 'No available shows'}
                        </small>
                      </Link>
                    );
                  })}
              </div>
            </section>
          ),
      )}
      <Credits />
    </section>
  );
}
export function Movies({
  token,
  city,
  point,
  term,
  home = false,
  onUnauthorized,
}: {
  token: string;
  city: string;
  point?: Point;
  home?: boolean;
  term?: string;
  onUnauthorized: () => void;
}) {
  const { movieId } = useParams();
  const [version, retry] = useState(0);
  const result = useEventsResource<Collection>(
    '/cinema?discovery=true&city=' + encodeURIComponent(city),
    token,
    version,
    onUnauthorized,
  );
  if (!result) return <div className="skeleton" aria-label="Loading movies" />;
  if (!result.data) return <Failure error={result.error} retry={() => retry(version + 1)} />;
  const data = result.data;
  const movie = data.movies.find((m) => m.id === movieId);
  if (movieId)
    return movie ? (
      <Film key={city + movieId} movie={movie} data={data} city={city} point={point} />
    ) : (
      <Empty art="retro-search-spotlight" text="Film unavailable" />
    );
  return data.movies.length ? <Library term={term} data={data} home={home} /> : null;
}
