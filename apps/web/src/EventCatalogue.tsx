import { useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { BookingPanel } from './BookingPanel';
import { useBookingClock } from './bookings';
import { categories, eventTime, money, useEventsResource, type EventPage, type SceneEvent } from './events';

export const action = 'rounded-lg bg-[#d8fa68] px-4 py-2 font-semibold text-[#171713] disabled:opacity-50';
export const secondary = 'rounded-lg border border-white/25 px-3 py-2 disabled:opacity-50';

export function EventFilters({ onApply }: { onApply: (query: string) => void }) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const params = new URLSearchParams();
    for (const [name, value] of data) {
      if (!value || typeof value !== 'string' || !value.trim()) continue;
      if (name === 'from_date' || name === 'to_date') {
        params.set(name, value + (name === 'from_date' ? 'T00:00:00+05:30' : 'T23:59:59.999999+05:30'));
      } else params.set(name, value.trim());
    }
    onApply(params.toString());
  }
  return (
    <form onSubmit={submit} className="mb-8 grid gap-3 rounded-xl border border-white/15 p-4 sm:grid-cols-3">
      <label className="sm:col-span-2">Search events<input name="name" placeholder="Artist, show or event" /></label>
      <label>Category<select name="category" className="mt-2 block w-full rounded bg-[#22221c] p-3 capitalize">
        <option value="">All categories</option>
        {categories.map(category => <option key={category}>{category}</option>)}
      </select></label>
      <label>City<input name="city" placeholder="All cities" /></label>
      <label>Venue<input name="venue" placeholder="All venues" /></label>
      <label>From date (IST)<input name="from_date" type="date" /></label>
      <label>To date (IST)<input name="to_date" type="date" /></label>
      <label>Minimum price<input name="min_price" type="number" min="0" step="0.01" /></label>
      <label>Maximum price<input name="max_price" type="number" min="0" step="0.01" /></label>
      <div className="flex gap-3 sm:col-span-3">
        <button className={action}>Apply filters</button>
        <button className={secondary} type="reset" onClick={() => onApply('')}>Clear</button>
      </div>
    </form>
  );
}

const posterColors = {
  movie: 'bg-[#3d2c63]', concert: 'bg-[#523047]', comedy: 'bg-[#63452a]',
  sports: 'bg-[#294c45]', conference: 'bg-[#30425f]', theatre: 'bg-[#543235]',
};

function Poster({ event, banner = false }: { event: SceneEvent; banner?: boolean }) {
  const source = (banner && event.banner_url) || event.poster_url;
  const [failedSource, setFailedSource] = useState<string>();
  return (
    <div className={`relative grid aspect-[16/9] overflow-hidden rounded-xl p-5 ${posterColors[event.category]}`}>
      {source && source !== failedSource
        ? <img src={source} alt="" loading="lazy" referrerPolicy="no-referrer" className="absolute inset-0 h-full w-full object-cover" onError={() => setFailedSource(source)} />
        : <div aria-hidden className="self-end text-3xl font-black uppercase tracking-tighter">{event.name}</div>}
    </div>
  );
}

function Availability({ event }: { event: SceneEvent }) {
  return <span className={event.available_seats ? 'text-[#d8fa68]' : 'text-[#ffb9a7]'}>
    {event.available_seats ? `${event.available_seats} seats available` : 'Sold out'}
  </span>;
}

export function EventCatalogue({ token }: { token: string }) {
  const now = useBookingClock();
  const [filters, setFilters] = useState('');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const result = useEventsResource<EventPage>(`/events/search?limit=12&offset=${offset}&${filters}`, token, version);
  return (
    <>
      <h2 className="mb-5 text-3xl font-bold md:text-5xl">Discover events</h2>
      <EventFilters onApply={query => { setFilters(query); setOffset(0); setVersion(version + 1); }} />
      {!result && <div role="status" aria-label="Loading events" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }, (_, i) => <div key={i} className="h-52 animate-pulse rounded-xl bg-white/10" />)}
      </div>}
      {result?.error && <p role="alert">{result.error} <button className="underline" onClick={() => setVersion(version + 1)}>Retry</button></p>}
      {result?.data && (result.data.items.length ? <>
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {result.data.items.map(event => <li key={event.id} className="rounded-xl border border-white/15 p-3">
            <Poster event={event} />
            <div className="grid gap-1 p-2">
              <p className="text-sm capitalize text-white/65">{event.category}{event.is_simulated && ' · Simulated event'}</p>
              <Link to={`/events/${event.id}`} className="text-xl font-semibold underline-offset-4 hover:underline">{event.name}</Link>
              <p>{event.venue}, {event.city}</p>
              <time dateTime={event.starts_at}>{eventTime.format(new Date(event.starts_at))} IST</time>
              <p>From {money.format(Number(event.ticket_price))}</p>
              <Availability event={event} />
              {event.available_seats > 0 && Date.parse(event.starts_at) > now
                ? <Link to={`/events/${event.id}`} className={`mt-2 w-fit ${action}`}>Book</Link>
                : <button type="button" disabled className={`mt-2 w-fit ${action}`}>Book</button>}
            </div>
          </li>)}
        </ul>
        <Pagination offset={offset} total={result.data.total} size={12} onPage={setOffset} />
      </> : <p>No events match your filters.</p>)}
    </>
  );
}

export function Pagination({ offset, size, total, onPage }: {
  offset: number; size: number; total: number; onPage: (offset: number) => void;
}) {
  if (total <= size && offset === 0) return null;
  return <nav aria-label="Event pages" className="my-5 flex flex-wrap items-center gap-3">
    <button className={secondary} disabled={!offset} onClick={() => onPage(offset - size)}>Previous</button>
    <span>{total ? Math.min(offset + 1, total) : 0}–{Math.min(offset + size, total)} of {total}</span>
    <button className={secondary} disabled={offset + size >= total} onClick={() => onPage(offset + size)}>Next</button>
  </nav>;
}

export function EventDetails({ token, userId, demo, onUnauthorized }: { token: string; userId: string; demo?: boolean; onUnauthorized: () => void }) {
  const { id } = useParams();
  const [version, setVersion] = useState(0);
  const result = useEventsResource<SceneEvent>(`/events/${id}`, token, version, onUnauthorized);
  const event = result?.data;
  return <>
    <Link to="/" className="mb-4 inline-block underline">Back to events</Link>
    {!result && <p role="status">Loading event…</p>}
    {result?.error && <p role="alert">{result.error} <button className="underline" onClick={() => setVersion(version + 1)}>Retry</button></p>}
    {event && <article className="grid gap-4">
      <Poster event={event} banner />
      <p className="capitalize">{event.category}{event.is_simulated && ' · Simulated event'}</p>
      <h2 className="text-4xl font-bold">{event.name}</h2>
      <p>{event.description}</p>
      <p>{event.venue}, {event.city}</p>
      <time dateTime={event.starts_at}>{eventTime.format(new Date(event.starts_at))} IST</time>
      <p>{money.format(Number(event.ticket_price))} per ticket</p>
      <Availability event={event} />
    </article>}
    <BookingPanel key={`${userId}:${id}`} eventId={id ?? ''} userId={userId} demo={demo} event={event} token={token} refresh={() => setVersion(current => current + 1)} onUnauthorized={onUnauthorized} />
  </>;
}
