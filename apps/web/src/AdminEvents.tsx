import { Dialog, Failure, Empty } from './Ui';
import { bookingPrice, useBookingClock } from './bookings';
import { useState, type FormEvent } from 'react';
import { ApiError, apiRequest } from './auth';
import { EventFilters } from './Filters';
import { Pagination } from './Discovery';
import { categories, eventTime, useEventsResource, type EventPage, type SceneEvent } from './events';

type Editor = { mode: 'create' } | { mode: 'edit' | 'seats' | 'archive'; event: SceneEvent };

function indiaInput(value: string) {
  return new Date(new Date(value).getTime() + 330 * 60_000).toISOString().slice(0, 16);
}

function EventForm({
  event,
  busy,
  onSubmit,
}: {
  event?: SceneEvent;
  busy: boolean;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <form onSubmit={onSubmit} className="grid gap-3 sm:grid-cols-2">
      <p className="kicker sm:col-span-2">Event information</p>
      <label>
        Code
        <input
          name="code"
          required
          maxLength={32}
          pattern="[A-Za-z0-9_\-]+"
          defaultValue={event?.code}
        />
      </label>
      <label>
        Event name
        <input name="name" required maxLength={160} defaultValue={event?.name} />
      </label>
      <p className="kicker sm:col-span-2">Location & schedule · IST</p>
      <label>
        Venue
        <input name="venue" required maxLength={160} defaultValue={event?.venue} />
      </label>
      <label>
        City
        <input name="city" required maxLength={80} defaultValue={event?.city} />
      </label>
      <label>
        Category
        <select name="category" defaultValue={event?.category ?? 'concert'} className="capitalize">
          {categories.map((category) => (
            <option key={category}>{category}</option>
          ))}
        </select>
      </label>
      <label>
        Start time
        <input
          aria-description="Indian Standard Time"
          name="starts_at"
          type="datetime-local"
          required
          defaultValue={event ? indiaInput(event.starts_at) : ''}
        />
      </label>
      <p className="kicker sm:col-span-2">Pricing & capacity</p>
      <label>
        Ticket price
        <input
          name="ticket_price"
          required
          type="number"
          min="0"
          max="99999999.99"
          step="0.01"
          defaultValue={event?.ticket_price}
        />
      </label>
      {!event && (
        <label>
          Capacity
          <input name="capacity" required type="number" min="1" max="1000000" step="1" />
        </label>
      )}
      <p className="kicker sm:col-span-2">Artwork & description</p>
      <label>
        Poster URL
        <input
          name="poster_url"
          type="url"
          defaultValue={event?.poster_url?.startsWith('/art/') ? '' : (event?.poster_url ?? '')}
        />
      </label>
      <label>
        Banner URL
        <input name="banner_url" type="url" defaultValue={event?.banner_url ?? ''} />
      </label>
      <label className="sm:col-span-2">
        Description
        <textarea
          name="description"
          required
          maxLength={4000}
          rows={4}
          defaultValue={event?.description}
        />
      </label>
      <button className="btn" disabled={busy}>
        Save event
      </button>
    </form>
  );
}

export default function AdminEvents({
  token,
  inventory,
  onUnauthorized,
}: {
  token: string;
  inventory: boolean;
  onUnauthorized: () => void;
}) {
  const now = useBookingClock();
  const [availability, status] = useState('');
  const [filters, setFilters] = useState('');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [editor, setEditor] = useState<Editor>();
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState('');
  const [error, setError] = useState('');
  const result = useEventsResource<EventPage>(
    `/events/search?exclude_screenings=true&include_past=true&limit=20&offset=${offset}&${availability ? 'availability=' + availability + '&' : ''}${filters}`,
    token,
    version,
    onUnauthorized,
  );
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
        const updated = await apiRequest<SceneEvent>(endpoint + '/add-seats', token, 'POST', {
          seats: Number(form?.get('seats')),
        });
        setSuccess(
          `Seats added. ${updated.available_seats} of ${updated.capacity} available at ${updated.name}.`,
        );
      } else {
        const fields: Record<string, unknown> = Object.fromEntries(form ?? []);
        if (selected && fields.starts_at === indiaInput(selected.starts_at)) {
          delete fields.starts_at;
        } else fields.starts_at = String(fields.starts_at) + '+05:30';
        if (fields.capacity) fields.capacity = Number(fields.capacity);
        fields.poster_url ||= null;
        if (!fields.poster_url && selected?.poster_url?.startsWith('/art/')) delete fields.poster_url;
        fields.banner_url ||= null;
        await apiRequest(endpoint, token, selected ? 'PUT' : 'POST', fields);
        setSuccess(selected ? 'Event updated.' : 'Event created.');
      }
      setEditor(undefined);
      setOffset(0);
      setVersion(version + 1);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) return onUnauthorized();
      setError(
        failure instanceof ApiError
          ? failure.message
          : 'Could not verify the change. Reload to check before submitting again.',
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-3xl font-bold">{inventory ? 'Inventory' : 'Manage events'}</h2>
        {!inventory && (
          <button className="btn" disabled={busy} onClick={() => open({ mode: 'create' })}>
            Create event
          </button>
        )}
      </div>
      {success && (
        <p role="status" className="mb-4 available">
          {success}
        </p>
      )}
      {editor && (
        <Dialog
          busy={busy}
          close={() => setEditor(undefined)}
          title={
            editor.mode === 'create'
              ? 'New event'
              : editor.mode === 'edit'
                ? 'Edit event'
                : editor.mode === 'seats'
                  ? 'Increase capacity'
                  : `Archive ${editor.event.name}?`
          }
        >
          {(editor.mode === 'create' || editor.mode === 'edit') && (
            <EventForm key={selected?.id ?? 'new'} event={selected} busy={busy} onSubmit={mutate} />
          )}
          {editor.mode === 'seats' && (
            <form onSubmit={mutate} className="flex flex-wrap items-end gap-3">
              <p className="w-full">
                {editor.event.name} · {editor.event.available_seats} available / {editor.event.capacity}{' '}
                capacity
              </p>
              <label>
                Seats to add
                <input
                  name="seats"
                  required
                  type="number"
                  min="1"
                  max={Math.max(1, 1_000_000 - editor.event.capacity)}
                  step="1"
                />
              </label>
              <button className="btn" disabled={busy}>
                Confirm seats
              </button>
            </form>
          )}
          {editor.mode === 'archive' && (
            <>
              <p className="mb-3">
                This event will disappear from the catalogue. Its record will be kept.
              </p>
              <button className="btn" disabled={busy} onClick={() => void mutate()}>
                Confirm archive
              </button>
            </>
          )}
          {error && (
            <p role="alert" className="mt-3 text-[#ffb9a7]">
              {error}
            </p>
          )}
          <button className="mt-4 underline" disabled={busy} onClick={() => setEditor(undefined)}>
            Cancel
          </button>
        </Dialog>
      )}
      <label className="block mb-3 max-w-xs">
        Status
        <select
          value={availability}
          onChange={(e) => {
            status(e.target.value);
            setOffset(0);
          }}
        >
          <option value="">All published</option>
          <option value="available">Available</option>
          <option value="sold">Sold out</option>
          <option value="past">Past</option>
        </select>
      </label>
      <EventFilters
        query={filters}
        onApply={(query) => {
          setFilters(query);
          setOffset(0);
          setVersion(version + 1);
        }}
      />
      {!result && (
        <p role="status" className="skeleton">
          Loading events…
        </p>
      )}
      {result?.error && <Failure error={result.error} retry={() => setVersion(version + 1)} />}
      {result?.data && (
        <>
          {result.data.items.length ? (
            <ul className="records">
              {result.data.items.map((event) => (
                <li key={event.id} className="record">
                  <div>
                    <img
                      loading="lazy"
                      className="float-left mr-3 rounded-lg object-cover"
                      height="62"
                      width="62"
                      alt=""
                      src={event.poster_url || '/art/' + event.category + '.svg'}
                    />
                    <h3 className="text-lg font-semibold">{event.name}</h3>
                    <p>
                      {event.code} · {event.category} · {event.venue}, {event.city} ·{' '}
                      {eventTime.format(new Date(event.starts_at))} IST
                    </p>
                    <p>
                      {Date.parse(event.starts_at) <= now
                        ? 'Past'
                        : event.available_seats
                          ? 'Upcoming'
                          : 'Sold out'}{' '}
                      · {bookingPrice(event.ticket_price)}
                    </p>
                  </div>
                  <div>
                    <meter
                      className="w-full"
                      aria-label="Available seats"
                      max={event.capacity}
                      value={event.available_seats}
                    />
                    <p>
                      {event.available_seats} available / {event.capacity} capacity
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      className="outlineBtn"
                      hidden={inventory}
                      disabled={busy}
                      onClick={() => open({ mode: 'edit', event })}
                    >
                      Edit
                    </button>
                    <button
                      className="outlineBtn"
                      disabled={busy || event.capacity >= 1_000_000}
                      onClick={() => open({ mode: 'seats', event })}
                    >
                      Add seats
                    </button>
                    <button
                      className="outlineBtn"
                      hidden={inventory}
                      disabled={busy}
                      onClick={() => open({ mode: 'archive', event })}
                    >
                      Archive
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty text="No events match your filters." art="inventory-controls" />
          )}
          <Pagination total={result.data.total} size={20} offset={offset} onPage={setOffset} />
        </>
      )}
    </>
  );
}
