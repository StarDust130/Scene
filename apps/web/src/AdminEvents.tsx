import { useState, type FormEvent } from 'react';
import { apiRequest } from './auth';
import { action, EventFilters, Pagination, secondary } from './EventCatalogue';
import { categories, eventTime, useEventsResource, type EventPage, type SceneEvent } from './events';

type Editor =
  | { mode: 'create' }
  | { mode: 'edit' | 'seats' | 'archive'; event: SceneEvent };

function indiaInput(value: string) {
  return new Date(new Date(value).getTime() + 330 * 60_000).toISOString().slice(0, 16);
}

function EventForm({ event, busy, onSubmit }: {
  event?: SceneEvent; busy: boolean; onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return <form onSubmit={onSubmit} className="grid gap-3 sm:grid-cols-2">
    <label>Code<input name="code" required maxLength={32} pattern="[A-Za-z0-9_\-]+" defaultValue={event?.code} /></label>
    <label>Event name<input name="name" required maxLength={160} defaultValue={event?.name} /></label>
    <label>Venue<input name="venue" required maxLength={160} defaultValue={event?.venue} /></label>
    <label>City<input name="city" required maxLength={80} defaultValue={event?.city} /></label>
    <label>Category<select name="category" defaultValue={event?.category ?? 'concert'} className="mt-2 block w-full rounded bg-[#22221c] p-3 capitalize">
      {categories.map(category => <option key={category}>{category}</option>)}
    </select></label>
    <label>Start time<input aria-description="Indian Standard Time" name="starts_at" type="datetime-local" required defaultValue={event ? indiaInput(event.starts_at) : ''} /></label>
    <label>Ticket price<input name="ticket_price" required type="number" min="0" max="99999999.99" step="0.01" defaultValue={event?.ticket_price} /></label>
    {!event && <label>Capacity<input name="capacity" required type="number" min="1" max="1000000" step="1" /></label>}
    <label>Poster URL<input name="poster_url" type="url" defaultValue={event?.poster_url ?? ''} /></label>
    <label>Banner URL<input name="banner_url" type="url" defaultValue={event?.banner_url ?? ''} /></label>
    <label className="sm:col-span-2">Description<textarea name="description" required maxLength={4000} rows={4} defaultValue={event?.description} className="mt-2 block w-full rounded border border-white/25 bg-[#22221c] p-3" /></label>
    <button className={action} disabled={busy}>Save event</button>
  </form>;
}

export function AdminEvents({ token }: { token: string }) {
  const [filters, setFilters] = useState('');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [editor, setEditor] = useState<Editor>();
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState('');
  const [error, setError] = useState('');
  const result = useEventsResource<EventPage>(`/events/search?include_past=true&limit=20&offset=${offset}&${filters}`, token, version);
  const selected = editor?.mode !== 'create' ? editor?.event : undefined;

  function open(next: Editor) {
    setEditor(next);
    setError('');
    setSuccess('');
  }

  async function mutate(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    if (!editor || busy) return;
    const form = event ? new FormData(event.currentTarget) : undefined;
    const endpoint = selected ? `/events/${selected.id}` : '/events';
    setError('');
    setSuccess('');
    setBusy(true);
    try {
      if (editor.mode === 'archive') {
        await apiRequest(endpoint, token, 'DELETE');
        setSuccess('Event archived.');
      } else if (editor.mode === 'seats') {
        await apiRequest(endpoint + '/add-seats', token, 'POST', { seats: Number(form?.get('seats')) });
        setSuccess('Seats added.');
      } else {
        const fields: Record<string, unknown> = Object.fromEntries(form ?? []);
        if (selected && fields.starts_at === indiaInput(selected.starts_at)) {
          delete fields.starts_at;
        } else fields.starts_at = String(fields.starts_at) + '+05:30';
        if (fields.capacity) fields.capacity = Number(fields.capacity);
        fields.poster_url ||= null;
        fields.banner_url ||= null;
        await apiRequest(endpoint, token, selected ? 'PUT' : 'POST', fields);
        setSuccess(selected ? 'Event updated.' : 'Event created.');
      }
      setEditor(undefined);
      setOffset(0);
      setVersion(version + 1);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Unable to save the event.');
    } finally {
      setBusy(false);
    }
  }

  return <>
    <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
      <h2 className="text-3xl font-bold">Manage events</h2>
      <button className={action} disabled={busy} onClick={() => open({ mode: 'create' })}>Create event</button>
    </div>
    {success && <p role="status" className="mb-4 text-[#d8fa68]">{success}</p>}
    {editor && <section className="mb-6 rounded-xl border border-white/25 p-4">
      <h3 className="mb-4 text-xl font-bold">
        {editor.mode === 'create' ? 'New event' : editor.mode === 'edit' ? 'Edit event'
          : editor.mode === 'seats' ? 'Increase capacity' : `Archive ${editor.event.name}?`}
      </h3>
      {(editor.mode === 'create' || editor.mode === 'edit') &&
        <EventForm key={selected?.id ?? 'new'} event={selected} busy={busy} onSubmit={mutate} />}
      {editor.mode === 'seats' && <form onSubmit={mutate} className="flex flex-wrap items-end gap-3">
        <label>Seats to add<input name="seats" required type="number" min="1" max={Math.max(1, 1_000_000 - editor.event.capacity)} step="1" /></label>
        <button className={action} disabled={busy}>Confirm seats</button>
      </form>}
      {editor.mode === 'archive' && <>
        <p className="mb-3">This event will disappear from the catalogue. Its record will be kept.</p>
        <button className={action} disabled={busy} onClick={() => void mutate()}>Confirm archive</button>
      </>}
      {error && <p role="alert" className="mt-3 text-[#ffb9a7]">{error}</p>}
      <button className="mt-4 underline" disabled={busy} onClick={() => setEditor(undefined)}>Cancel</button>
    </section>}
    <EventFilters onApply={query => { setFilters(query); setOffset(0); setVersion(version + 1); }} />
    {!result && <p role="status">Loading events…</p>}
    {result?.error && <p role="alert">{result.error} <button className="underline" onClick={() => setVersion(version + 1)}>Retry</button></p>}
    {result?.data && <>
      {result.data.items.length ? <ul className="grid gap-3">
        {result.data.items.map(event => <li key={event.id} className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-white/15 p-4">
          <div>
            <h3 className="text-lg font-semibold">{event.name}</h3>
            <p>{event.code} · {event.city} · {eventTime.format(new Date(event.starts_at))} IST</p>
            <p>{event.available_seats} available / {event.capacity} capacity</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button className={secondary} disabled={busy} onClick={() => open({ mode: 'edit', event })}>Edit</button>
            <button className={secondary} disabled={busy || event.capacity >= 1_000_000} onClick={() => open({ mode: 'seats', event })}>Add seats</button>
            <button className={secondary} disabled={busy} onClick={() => open({ mode: 'archive', event })}>Archive</button>
          </div>
        </li>)}
      </ul> : <p>No events match your filters.</p>}
      <Pagination total={result.data.total} size={20} offset={offset} onPage={setOffset} />
    </>}
  </>;
}
