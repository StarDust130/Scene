import { useState, type FormEvent } from 'react';
import { ApiError, apiRequest } from './auth';
import { type Movie, type Collection, type Cinema, type Screen, centres } from './cinema';
import { eventTime, useEventsResource } from './events';
import { Credits, Cover } from './Movies';
import { Dialog, Failure } from './Ui';
import { bookingPrice } from './bookings';

type Save = (path: string, body: object, method?: string) => void;
function VenueEditor({ venue, save }: { venue?: Cinema; save: Save }) {
  return (
    <form
      className="row"
      onSubmit={(e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        save('cinemas', {
          id: venue?.id,
          name: form.get('name'),
          address: form.get('address') || null,
          city: form.get('city'),
          active: venue?.active ?? true,
        });
      }}
    >
      <label>
        Cinema name
        <input required name="name" maxLength={160} defaultValue={venue?.name} />
      </label>
      <label>
        Address
        <input name="address" maxLength={240} defaultValue={venue?.address || ''} />
      </label>
      <label>
        City
        <select name="city" defaultValue={venue?.city}>
          {Object.keys(centres).map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      </label>
      <button className="btn">{venue ? 'Update' : 'Create fictional cinema'}</button>
    </form>
  );
}
function Layout({ data, save }: { data: Collection; save: Save }) {
  const [id, select] = useState('');
  const screen = data.screens.find((s) => s.id === id);
  const [rows, setRows] = useState(7),
    [blocks, setBlocks] = useState('3,6,3');
  const parts = blocks.split(',').map(Number);
  const valid =
    parts.length <= 4 &&
    parts.every((n) => Number.isInteger(n) && n > 0 && n <= 12) &&
    Number.isInteger(rows) &&
    rows <= 20 &&
    rows > 0;
  function load(item?: Screen) {
    select(item?.id || '');
    setRows(item?.rows || 7);
    setBlocks(item?.blocks.join(',') || '3,6,3');
  }
  return (
    <>
      <label>
        Screen template
        <select value={id} onChange={(e) => load(data.screens.find((s) => s.id === e.target.value))}>
          <option value="">New screen</option>
          {data.screens.map((s) => (
            <option value={s.id} key={s.id}>
              {data.cinemas.find((c) => c.id === s.cinema_id)?.name} · {s.name}
              {s.active ? '' : ' (inactive)'}
            </option>
          ))}
        </select>
      </label>
      <form
        key={id}
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          save('screens', {
            ...Object.fromEntries(form),
            id: screen?.id,
            rows,
            blocks: parts,
            active: form.has('active'),
          });
        }}
      >
        <div className="row">
          <label>
            Cinema
            <select name="cinema_id" required defaultValue={screen?.cinema_id}>
              {data.cinemas
                .filter((c) => !screen || screen.cinema_id === c.id)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Screen name
            <input required maxLength={50} readOnly={!!screen} name="name" defaultValue={screen?.name} />
          </label>
          <label>
            Rows
            <input
              type="number"
              min={1}
              max={20}
              required
              value={rows}
              onChange={(e) => setRows(Number(e.target.value))}
            />
          </label>
          <label>
            Seat blocks
            <input value={blocks} onChange={(e) => setBlocks(e.target.value)} />
          </label>
          <label>
            Active
            <input type="checkbox" name="active" defaultChecked={screen?.active ?? true} />
          </label>
        </div>
        <p>Separate blocks with commas to add aisles. Layout edits apply to new screenings only.</p>
        {valid ? (
          <div className="layoutPreview">
            <h3>{rows * parts.reduce((a, b) => a + b)} seats</h3>
            {Array.from({ length: rows }, (_, i) => (
              <div className="previewRow" key={i}>
                {String.fromCharCode(65 + i)}
                {parts.map((n, k) => (
                  <span key={k}>
                    {Array.from({ length: n }, (_, j) => (
                      <i key={j} />
                    ))}
                  </span>
                ))}
              </div>
            ))}
          </div>
        ) : (
          <p role="alert">Choose 1–20 rows and up to four blocks of 1–12 seats.</p>
        )}
        <button className="btn" disabled={!valid}>
          Save screen
        </button>
      </form>
    </>
  );
}
export default function FilmAdmin({
  token,
  section,
  onUnauthorized,
}: {
  token: string;
  section: string;
  onUnauthorized: () => void;
}) {
  const [filter, find] = useState(''),
    [page, go] = useState(0);
  const [v, bump] = useState(0),
    [busy, set] = useState(false),
    [message, note] = useState(''),
    [error, fail] = useState('');
  const [preview, show] = useState<Movie>(),
    [query, type] = useState(''),
    [city, choose] = useState(''),
    [archive, ask] = useState('');
  const result = useEventsResource<Collection>('/cinema', token, v, onUnauthorized);
  async function save(path: string, body: object, method = 'POST') {
    if (busy) return;
    set(true);
    fail('');
    note('');
    try {
      const response = await apiRequest<Movie & { created?: number }>(
        path.startsWith('/') ? path : '/cinema/' + path,
        token,
        method,
        body,
      );
      if (path === 'preview') {
        show(response);
        return;
      }
      note(response?.created !== undefined ? response.created + ' screenings created' : 'Saved');
      show(undefined);
      bump(v + 1);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) onUnauthorized();
      else fail(e instanceof ApiError ? e.message : 'Unable to verify the change. Reload and check.');
    } finally {
      ask('');
      set(false);
    }
  }
  function schedule(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    save('screenings', { ...fields, starts_at: fields.starts_at + '+05:30' });
  }
  const d = result?.data;
  const matches = (text: string) => text.toLowerCase().includes(filter.trim().toLowerCase());
  const shows = d?.shows.filter((s) => matches(s.name + ' ' + s.venue + ' ' + s.screen)) || [];
  return (
    <div className="stack">
      <h1 className="capitalize">{section}</h1>
      {error && <p role="alert">{error}</p>}
      {(busy || message) && <p role="status">{busy ? 'Working…' : message}</p>}
      {result?.error && <Failure error={result.error} retry={() => bump(v + 1)} />}
      {!result && <p>Opening catalogue…</p>}
      {d && (
        <fieldset className="stack" disabled={busy}>
          {section !== 'screens' && (
            <input
              className="max-w-md"
              type="search"
              placeholder={'Search ' + section}
              aria-label={'Search ' + section}
              value={filter}
              onChange={(e) => {
                find(e.target.value);
                go(0);
              }}
            />
          )}
          {section === 'movies' && (
            <>
              <div className="row">
                <label>
                  IMDb ID or title
                  <input
                    value={query}
                    onChange={(e) => {
                      type(e.target.value);
                      show(undefined);
                    }}
                  />
                </label>
                <button
                  className="btn"
                  disabled={!query.trim()}
                  onClick={() => save('preview', { query })}
                >
                  Preview OMDb
                </button>
                <button className="outlineBtn" onClick={() => save('season', {})}>
                  Load Bengaluru season
                </button>
                <button className="outlineBtn" onClick={() => save('fixtures', {})}>
                  Load offline collection
                </button>
              </div>
              {preview && (
                <div className="row">
                  <Cover movie={preview} />
                  <div>
                    <h3>{preview.title}</h3>
                    <p>
                      {preview.genre} · {preview.year}
                    </p>
                    <p>{preview.plot}</p>
                    <button className="btn" onClick={() => save('import', { query: preview.id })}>
                      Import movie
                    </button>
                  </div>
                </div>
              )}
              {d.movies
                .filter((m) => matches(m.title + m.id))
                .map((m) => (
                  <article key={m.id} className="venueLine">
                    <Cover movie={m} />
                    <div className="flex-1">
                      <h3>{m.title}</h3>
                      <p>
                        {m.source} · {m.id} · {d.shows.filter((s) => s.movie_id === m.id).length} shows
                      </p>
                    </div>
                    <form
                      className="row"
                      onSubmit={(e) => {
                        e.preventDefault();
                        save('trailer', {
                          id: m.id,
                          trailer: new FormData(e.currentTarget).get('video') || null,
                        });
                      }}
                    >
                      <label>
                        Verified YouTube ID
                        <input
                          name="video"
                          pattern="[A-Za-z0-9_\-]{11}"
                          defaultValue={m.trailer || ''}
                        />
                      </label>
                      <button className="outlineBtn">Save trailer</button>
                      <button
                        type="button"
                        onClick={() => save('import', { query: m.id, refresh: true })}
                      >
                        Refresh OMDb
                      </button>
                    </form>
                  </article>
                ))}
            </>
          )}
          {section === 'cinemas' && (
            <>
              <VenueEditor save={save} />
              <label>
                Filter city
                <select value={city} onChange={(e) => choose(e.target.value)}>
                  <option value="">All cities</option>
                  {Object.keys(centres).map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              {d.cinemas
                .filter((c) => matches(c.name) && (!city || c.city === city))
                .map((c) => (
                  <div className="venueLine" key={c.id}>
                    <div>
                      <h3>{c.name}</h3>
                      <p>
                        {c.city} · {c.address} · {c.source}
                      </p>
                    </div>
                    <div>
                      {c.source === 'Fictional' && <VenueEditor venue={c} save={save} />}
                      <button
                        className="outlineBtn"
                        onClick={() => save('cinemas', { ...c, active: !c.active })}
                      >
                        {c.active ? 'Deactivate' : 'Activate'}
                      </button>
                    </div>
                  </div>
                ))}
            </>
          )}
          {section === 'screens' && <Layout data={d} save={save} />}
          {section === 'screenings' && (
            <>
              <form className="row" onSubmit={schedule}>
                <label>
                  Movie
                  <select name="movie_id" required>
                    {d.movies.map((m) => (
                      <option value={m.id} key={m.id}>
                        {m.title}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Cinema & screen
                  <select name="screen_id" required>
                    {d.screens
                      .filter((s) => s.active && d.cinemas.find((c) => c.id === s.cinema_id)?.active)
                      .map((s) => (
                        <option key={s.id} value={s.id}>
                          {d.cinemas.find((c) => c.id === s.cinema_id)?.name} · {s.name}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  Start time (IST)
                  <input required type="datetime-local" name="starts_at" />
                </label>
                <label>
                  Language
                  <input required name="language" defaultValue="Original" />
                </label>
                <label>
                  Format
                  <select name="presentation">
                    <option>2D</option>
                    <option>3D</option>
                  </select>
                </label>
                <label>
                  Ticket price
                  <input type="number" required min="0" step="0.01" name="price" defaultValue="280.00" />
                </label>
                <button className="btn">Create screening</button>
                <button className="outlineBtn" type="button" onClick={() => save('generate', {})}>
                  Generate week
                </button>
              </form>
              <div className="row">
                <button className="outlineBtn" disabled={!page} onClick={() => go(page - 1)}>
                  Previous
                </button>
                {page + 1} / {Math.max(1, Math.ceil(shows.length / 15))} · {shows.length} shows
                <button
                  className="outlineBtn"
                  disabled={(page + 1) * 15 >= shows.length}
                  onClick={() => go(page + 1)}
                >
                  Next
                </button>
              </div>
              {shows.slice(page * 15, page * 15 + 15).map((s) => (
                <article className="venueLine" key={s.id}>
                  <div>
                    <h3>{s.name}</h3>
                    <p>
                      {s.venue} · {s.screen} · {s.city}
                    </p>
                    <p>
                      {eventTime.format(new Date(s.starts_at))} IST · {s.available_seats}/{s.capacity}{' '}
                      available · {s.reserved} reserved ·{' '}
                      {s.capacity - s.available_seats - (s.reserved || 0)} simulated closures ·{' '}
                      {bookingPrice(s.ticket_price)}
                    </p>
                  </div>
                  <form
                    className="row"
                    onSubmit={(e) => {
                      e.preventDefault();
                      save(
                        '/events/' + s.id,
                        { ticket_price: new FormData(e.currentTarget).get('price') },
                        'PUT',
                      );
                    }}
                  >
                    <label>
                      Price
                      <input
                        name="price"
                        type="number"
                        min="0"
                        required
                        step=".01"
                        defaultValue={s.ticket_price}
                      />
                    </label>
                    <button className="outlineBtn">Update price</button>
                    <button
                      type="button"
                      disabled={!!s.reserved}
                      title={s.reserved ? 'Confirmed reservations prevent archiving' : undefined}
                      onClick={() => ask(s.id)}
                    >
                      Archive
                    </button>
                  </form>
                </article>
              ))}
              {archive && (
                <Dialog title="Archive screening?" close={() => ask('')} busy={busy}>
                  <button className="btn" onClick={() => save('/events/' + archive, {}, 'DELETE')}>
                    Confirm archive
                  </button>
                </Dialog>
              )}
            </>
          )}
        </fieldset>
      )}
      <Credits />
    </div>
  );
}
