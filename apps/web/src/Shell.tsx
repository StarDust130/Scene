import { useState, useEffect, lazy, Suspense } from 'react';
import { Link, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import {
  Building,
  Armchair,
  LayoutDashboard,
  ClipboardList,
  ChevronDown,
  Compass,
  Film,
  LogOut,
  MapPin,
  Search,
  Ticket,
  UserRound,
  CalendarDays,
} from 'lucide-react';
import { apiRequest, ApiError, type User } from './auth';
import { useEventsResource, type EventPage } from './events';
import { Art, Brand, Boundary, Dialog, Failure } from './Ui';
import { MyBookings } from './MyBookings';
import { EventCatalogue } from './Discovery';
import { EventDetails } from './EventCatalogue';

import { Movies } from './Movies';
import { locate, type Point } from './cinema';
const FilmAdmin = lazy(() => import('./FilmAdmin'));
const AdminEvents = lazy(() => import('./AdminEvents'));

type Session = { user: User; token: string; onUnauthorized: () => void; logout: () => void };

function Cities({
  token,
  onUnauthorized,
  select,
  close,
}: { select: (city: string, point?: Point) => void; close: () => void } & Pick<
  Session,
  'token' | 'onUnauthorized'
>) {
  const [local, only] = useState(true);
  const [message, notify] = useState('');
  const [suggestion, suggest] = useState<{ city: string; point: Point }>();
  function detect() {
    const unavailable = () => notify('Choose manually. Location unavailable or permission denied.');
    if (!window.isSecureContext || !navigator.geolocation) return unavailable();
    suggest(undefined);
    notify('Locating…');
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        const point = { lat: coords.latitude, lon: coords.longitude };
        const city = locate(point, coords.accuracy);
        if (
          !Number.isFinite(coords.accuracy) ||
          coords.accuracy > 3000 ||
          !Number.isFinite(point.lat) ||
          !Number.isFinite(point.lon)
        )
          return notify('Choose manually. The location estimate is too imprecise.');
        if (city === 'Bengaluru') {
          suggest({ city, point });
          notify('Suggested city based on your approximate location.');
        } else notify('This location is outside our Bengaluru service area. Browse Bengaluru instead.');
      },
      (e) =>
        notify(
          'Choose manually. ' +
            (e.code === 1
              ? 'Location permission denied.'
              : e.code === 3
                ? 'Location timed out.'
                : 'Location unavailable.'),
        ),
      { timeout: 8000, maximumAge: 0 },
    );
  }
  const [query, search] = useState('');
  const [cities, set] = useState<string[]>();
  const [error, fail] = useState(false);
  const [version, retry] = useState(0);
  useEffect(() => {
    let active = true;
    async function load() {
      const catalogue = await apiRequest<{ region?: string }>(
        '/cinema?discovery=true&region_only=true',
        token,
      );
      if (!active) return;
      if (catalogue.region) {
        set(['Bengaluru']);
        return;
      }
      only(false);
      const names = new Set<string>(['Bengaluru']);
      let offset = 0;
      while (active) {
        const { items, total } = await apiRequest<EventPage>(
          '/events/search?exclude_screenings=true&limit=100&offset=' + offset,
          token,
        );
        items.forEach((event) => names.add(event.city));
        offset += items.length;
        if (!items.length || offset >= total) break;
      }
      if (active) set([...names].sort());
    }
    load().catch((e) => {
      if (active) {
        if (e instanceof ApiError && e.status === 401) onUnauthorized();
        else fail(true);
      }
    });
    return () => {
      active = false;
    };
  }, [token, onUnauthorized, version]);
  const matches = cities?.filter((city) => city.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <Dialog title="Where are you?" close={close}>
      <div className="stack">
        {local ? (
          <p>Scene currently serves Bengaluru only. Browse without sharing your location.</p>
        ) : (
          <div className="row">
            <Art name="retro-city-map" size={82} />
            <label className="flex-1">
              Find a city
              <input type="search" value={query} onChange={(e) => search(e.target.value)} />
            </label>
          </div>
        )}
        <button className="outlineBtn" disabled={message === 'Locating…'} onClick={detect}>
          Use my location
        </button>
        <p className="note">Compare nearby cinemas on this device. Only your selected city is saved.</p>
        {message && <p aria-live="polite">{message}</p>}
        {suggestion && (
          <button className="btn" onClick={() => select(suggestion.city, suggestion.point)}>
            Use {suggestion.city}
          </button>
        )}
        {!local && (
          <button className="btn" onClick={() => select('')}>
            All cities
          </button>
        )}
        {error ? (
          <Failure
            error="Unable to load cities."
            retry={() => {
              fail(false);
              retry(version + 1);
            }}
          />
        ) : !matches ? (
          <p role="status">Loading cities…</p>
        ) : matches.length ? (
          <div className="grid grid-cols-2 gap-2">
            {matches.map((city) => (
              <button className="outlineBtn" key={city} onClick={() => select(city)}>
                {city}
              </button>
            ))}
          </div>
        ) : (
          <p>No matching cities with upcoming events.</p>
        )}
      </div>
    </Dialog>
  );
}

export function Shell({ user, token, onUnauthorized, logout }: Session) {
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const [point, setPoint] = useState<Point>();
  const [preferred, setCity] = useState(() => localStorage.getItem('scene.browse') ?? 'Bengaluru');
  const [open, toggle] = useState(false);
  const admin = user.role === 'admin';
  const identity = user.is_demo ? 'Demo account' : (user.email ?? 'Verified phone account');
  const workspace = admin && (pathname === '/admin' || pathname.startsWith('/admin/'));
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname, search]);
  const coverage = useEventsResource<{ region?: string }>(
    '/cinema?discovery=true&region_only=true',
    token,
    Number(workspace),
    onUnauthorized,
  );
  const city = coverage?.data?.region || preferred;
  const account = (
    <section className="profile stack">
      <Art name="happy-popcorn" />
      <h2>Your account</h2>
      <h3>{user.name}</h3>
      <p>{identity}</p>
      <p className="kicker">{user.role}</p>
      {user.is_demo && (
        <p>Reservations are temporary. Signing in to the demo again creates a new account.</p>
      )}
      <button className="outlineBtn" onClick={() => toggle(true)}>
        <MapPin />
        {city || 'All cities'} · Change city
      </button>
      <Link className="btn" to="/bookings">
        My Bookings
      </Link>
      <button onClick={logout}>Sign out</button>
    </section>
  );
  const catalogue = (
    <EventCatalogue
      token={token}
      city={city}
      locked={!!coverage?.data?.region}
      onUnauthorized={onUnauthorized}
    />
  );
  const links = [
    ['/', 'Discover', Compass],
    ['/movies', 'Movies', Film],
    ['/events', 'Events', CalendarDays],
    ['/bookings', 'My Bookings', Ticket],
    ['/account', 'Account', UserRound],
  ] as const;
  if (workspace)
    return (
      <div className="workspace">
        <aside>
          <Link to="/">
            <Brand />
          </Link>
          <p className="kicker">Administration</p>
          <nav className="stack">
            <NavLink end to="/admin">
              <LayoutDashboard size={17} />
              Overview
            </NavLink>
            <NavLink to="/admin/events">
              <CalendarDays size={17} />
              Manage events
            </NavLink>
            <NavLink to="/admin/inventory">
              <ClipboardList size={17} />
              Inventory
            </NavLink>
            {['Movies', 'Cinemas', 'Screens', 'Screenings'].map((title, i) => (
              <NavLink key={title} to={'/admin/' + title.toLowerCase()}>
                {[Film, Building, Armchair, CalendarDays].map(
                  (Icon, n) => i === n && <Icon key={n} size={17} />,
                )}
                {title}
              </NavLink>
            ))}
            <Link to="/">Customer site ↗</Link>
            <Link to="/account">Account</Link>
            <button onClick={logout}>Sign out</button>
          </nav>
        </aside>
        <main>
          <Boundary key={pathname}>
            <Suspense fallback={<p role="status">Opening workspace…</p>}>
              {pathname === '/admin' ? (
                <div className="overview stack">
                  <p className="kicker">Scene operations</p>
                  <h2>Welcome, {user.name}</h2>
                  <Overview token={token} onUnauthorized={onUnauthorized} />
                  <div className="row">
                    <Link className="btn" to="/admin/events">
                      Open catalogue
                    </Link>
                    <Link className="outlineBtn" to="/admin/inventory">
                      Review inventory
                    </Link>
                  </div>
                </div>
              ) : pathname === '/admin/events' || pathname === '/admin/inventory' ? (
                <AdminEvents
                  inventory={pathname === '/admin/inventory'}
                  token={token}
                  onUnauthorized={onUnauthorized}
                />
              ) : (
                <FilmAdmin
                  token={token}
                  onUnauthorized={onUnauthorized}
                  section={pathname.split('/')[2]}
                />
              )}
            </Suspense>
          </Boundary>
        </main>
      </div>
    );
  return (
    <div>
      <header className="mast">
        <Link to="/">
          <Brand />
        </Link>
        <button className="city" aria-label="Choose city" onClick={() => toggle(true)}>
          <MapPin size={17} />
          <span>{city || 'All cities'}</span>
          <ChevronDown size={16} />
        </button>
        <nav aria-label="Main">
          {links.map(([to, title, Icon]) => (
            <NavLink key={to} to={to}>
              <Icon size={20} />
              {title}
            </NavLink>
          ))}
        </nav>
        <NavLink className="icon" aria-label="Search" to="/search">
          <Search />
        </NavLink>
        {admin && <Link to="/admin">Admin</Link>}
        {pathname !== '/account' && (
          <button className="icon" aria-label="Sign out" onClick={logout}>
            <LogOut size={19} />
          </button>
        )}
      </header>
      <main className="wrap">
        <Boundary key={pathname + search}>
          {pathname !== '/account' && (
            <div className="greeting note">
              <span>Welcome, {user.name}</span>
              {!user.email && <span>{identity}</span>}
            </div>
          )}
          <Routes>
            <Route
              path="/movies/:movieId"
              element={
                <Movies token={token} city={city} point={point} onUnauthorized={onUnauthorized} />
              }
            />
            <Route path="/admin/*" element={<p role="alert">Administrator access is required.</p>} />
            <Route
              path="/events/:id"
              element={
                <EventDetails
                  token={token}
                  demo={user.is_demo}
                  userId={user.id}
                  onUnauthorized={onUnauthorized}
                />
              }
            />
            <Route
              path="/bookings"
              element={<MyBookings token={token} onUnauthorized={onUnauthorized} />}
            />
            <Route path="/account" element={account} />
            <Route path="*" element={catalogue} />
          </Routes>
        </Boundary>
      </main>
      {open && (
        <Cities
          token={token}
          onUnauthorized={onUnauthorized}
          close={() => toggle(false)}
          select={(value, coords) => {
            setPoint(coords);
            localStorage.setItem('scene.browse', value);
            setCity(value);
            toggle(false);
            const params = new URLSearchParams(search);
            params.delete('offset');
            params.delete('city');
            navigate(
              pathname.startsWith('/movies/') ||
                ['/movies', '/events', '/search', '/', '/account'].includes(pathname)
                ? pathname + '?' + params
                : '/',
            );
          }}
        />
      )}
    </div>
  );
}

function Overview({ token, onUnauthorized }: Pick<Session, 'token' | 'onUnauthorized'>) {
  const [v, retry] = useState(0);
  const info = useEventsResource<Record<string, number>>('/cinema/overview', token, v, onUnauthorized);
  if (!info) return <p>Loading operations…</p>;
  if (!info.data) return <Failure error={info.error} retry={() => retry(v + 1)} />;
  return (
    <>
      <p className="note">
        Across all cities · Availability includes all upcoming events and screenings
      </p>
      <dl className="metrics">
        {Object.entries(info.data).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value.toLocaleString('en-IN')}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}
