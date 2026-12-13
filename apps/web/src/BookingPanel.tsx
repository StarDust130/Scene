import { TicketActions } from './DigitalTicket';
import { Auditorium, Summary } from './Auditorium';
import { Cover } from './Movies';
import { Art } from './Ui';
import { eventTime } from './events';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, apiRequest } from './auth';
import { bookingPrice, useBookingClock, type Booking } from './bookings';
import type { SceneEvent } from './events';

type Attempt = {
  key: string;
  tickets: number;
  seat_ids?: string[];
  expected_price?: string;
  labels?: string[];
};
export function BookingPanel({
  event,
  eventId,
  userId,
  demo,
  token,
  refresh,
  onUnauthorized,
}: {
  event?: SceneEvent;
  eventId: string;
  userId: string;
  demo?: boolean;
  token: string;
  refresh: () => void;
  onUnauthorized: () => void;
}) {
  const storageKey = `scene.booking.${userId}.${eventId}`;
  const [pending, setPending] = useState<Attempt | null>(() => {
    const saved = sessionStorage.getItem(storageKey);
    try {
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [quantity, setQuantity] = useState('1');
  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState<Booking>();
  const [error, setError] = useState('');
  const submitting = useRef(false);
  const receipt = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (confirmation) receipt.current?.focus();
  }, [confirmation]);
  const now = useBookingClock();
  const [selected, pick] = useState<string[]>([]);
  const [reviewPrice, review] = useState('');
  const room = event?.seating;
  const chosen = room?.seats.filter((s) => !s.booked && selected.includes(s.id)) || [];
  const lost = room?.seats.filter((s) => s.booked && selected.includes(s.id)) || [];
  const [lostLabels, unavailable] = useState<string[]>([]);
  if (lost.length) {
    unavailable(lost.map((s) => s.label));
    pick(chosen.map((s) => s.id));
    review('');
  }
  const reviewing =
    !!room && !!reviewPrice && reviewPrice === event?.ticket_price && chosen.length === selected.length;
  const tickets = room ? chosen.length : Number(quantity);
  const hasStarted = !!event && Date.parse(event.starts_at) <= now;
  const valid =
    !!event &&
    (room ? reviewing && tickets > 0 : /^[1-9][0-9]*$/.test(quantity)) &&
    tickets <= event.available_seats;

  async function submit(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault();
    if (submitting.current || (!pending && (!event || !valid || hasStarted))) return;
    const attempt: Attempt = pending ?? {
      key: crypto.randomUUID(),
      tickets,
      ...(room
        ? {
            seat_ids: chosen.map((s) => s.id),
            expected_price: event?.ticket_price,
            labels: chosen.map((s) => s.label),
          }
        : {}),
    };
    sessionStorage.setItem(storageKey, JSON.stringify(attempt));
    setPending(attempt);
    submitting.current = true;
    setBusy(true);
    setConfirmation(undefined);
    setError('');
    try {
      const saved = await apiRequest<Booking>(
        `/events/${eventId}/book`,
        token,
        'POST',
        { tickets: attempt.tickets, seat_ids: attempt.seat_ids, expected_price: attempt.expected_price },
        { 'Idempotency-Key': attempt.key },
      );
      if (
        attempt.seat_ids &&
        (saved.event_id !== eventId ||
          saved.tickets !== attempt.tickets ||
          !saved.seat_labels ||
          saved.seat_labels.length !== attempt.tickets ||
          !attempt.seat_ids.every((id) => saved.seat_ids?.includes(id)))
      )
        throw new Error('Unexpected allocation');
      setConfirmation(saved);
      review('');
      pick([]);
      sessionStorage.removeItem(storageKey);
      setPending(null);
      setQuantity('1');
      refresh();
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        onUnauthorized();
        return;
      }
      if (
        failure instanceof ApiError &&
        failure.status >= 400 &&
        failure.status < 500 &&
        ![408, 429].includes(failure.status)
      ) {
        sessionStorage.removeItem(storageKey);
        setPending(null);
        review('');
        if (attempt.seat_ids) pick(attempt.seat_ids);
      }
      setError(
        failure instanceof ApiError
          ? failure.message
          : 'Unable to confirm the booking. Check My Bookings before trying again.',
      );
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) refresh();
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  if (!event && !confirmation && !error && !pending) return null;
  return (
    <section
      id="checkout"
      tabIndex={-1}
      className={room && !confirmation && !pending ? 'cinemaCheckout stack' : 'checkout stack'}
    >
      {confirmation && (
        <div role="status" className="confirmed stack" tabIndex={-1} ref={receipt}>
          {confirmation.poster_url ? (
            <Cover movie={{ title: confirmation.event.name, poster: confirmation.poster_url }} />
          ) : (
            <Art name={confirmation.status === 'confirmed' ? 'celebration-orbit' : 'ticket-dark'} />
          )}
          <h3 className="text-xl font-bold text-[#d8fa68]">
            {confirmation.status === 'cancelled' ? 'Booking already cancelled' : 'Booking confirmed'}
          </h3>
          <p>{confirmation.event.name}</p>
          {confirmation.screen && (
            <p>
              {confirmation.screen} · {confirmation.status === 'cancelled' ? 'Released seats' : 'Seats'}{' '}
              · {confirmation.seat_labels?.join(', ')}
            </p>
          )}
          <p>
            {confirmation.event.venue}, {confirmation.event.city}
          </p>
          <p>{eventTime.format(new Date(confirmation.event.starts_at))} IST</p>
          <p>
            {confirmation.tickets} {confirmation.tickets === 1 ? 'ticket' : 'tickets'} ·{' '}
            {bookingPrice(confirmation.total_price)} final total
          </p>
          <p className="text-sm text-white/70">
            Booking reference <span className="block font-mono">{confirmation.id}</span>
          </p>
          {confirmation.expires_at && confirmation.status === 'confirmed' && (
            <p>
              Expires {eventTime.format(new Date(confirmation.expires_at))} IST if the event has not
              started.
            </p>
          )}
          <p className="text-sm text-white/70">
            Demo booking. No payment was taken and this is not valid for admission.
          </p>
          <TicketActions booking={confirmation} />
          <Link className="outlineBtn" to="/bookings">
            My Bookings
          </Link>
          <Link to="/">Continue exploring</Link>
        </div>
      )}
      {error && (
        <p role="alert" className="text-[#ffb9a7]">
          {error}
        </p>
      )}
      {!confirmation && !pending && event && room && !reviewing && (
        <>
          {!!lostLabels.length && <p className="sold">Unavailable · {lostLabels.join(', ')}</p>}
          {reviewPrice && reviewPrice !== event.ticket_price && (
            <p role="alert">Ticket price changed. Review the current price.</p>
          )}
          <Auditorium
            event={event}
            demo={demo}
            chosen={chosen}
            expired={hasStarted}
            refresh={refresh}
            toggle={(id) => {
              unavailable([]);
              setError('');
              review('');
              const keep = chosen.map((s) => s.id);
              pick(keep.includes(id) ? keep.filter((key) => key !== id) : [...keep, id]);
            }}
            review={() => {
              unavailable([]);
              setError('');
              pick(chosen.map((s) => s.id));
              review(event.ticket_price);
              window.scrollTo(0, 0);
            }}
          />
        </>
      )}
      {!confirmation && (pending || (event && (!room || reviewing))) && (
        <form onSubmit={submit} className="grid gap-3">
          {reviewing && event && !pending ? (
            <Summary event={event} chosen={chosen} change={() => review('')} />
          ) : (
            <h3 className="text-xl font-bold">Reserve tickets</h3>
          )}
          {demo && (
            <p className="text-sm text-white/70">
              Reviewer accounts have limited, temporary reservations to keep seats available for other
              customers.
            </p>
          )}
          {pending && (
            <p>
              Retry the pending reservation for {pending.tickets} tickets. {pending.labels?.join(', ')}
            </p>
          )}
          {!pending && event && !room && (
            <>
              {hasStarted && <p>This event has already started.</p>}
              <p>{bookingPrice(event.ticket_price)} per ticket</p>
              {!event.available_seats && <Art name="ticket-dark" />}
              <label htmlFor="quantity">Tickets</label>
              <div className="row">
                <button
                  type="button"
                  aria-label="Remove ticket"
                  className="outlineBtn"
                  disabled={busy || hasStarted || !valid || tickets <= 1}
                  onClick={() => setQuantity(String(tickets - 1))}
                >
                  −
                </button>
                <input
                  id="quantity"
                  type="number"
                  required
                  min="1"
                  max={event.available_seats}
                  step="1"
                  value={quantity}
                  onChange={(change) => setQuantity(change.target.value)}
                  disabled={busy || hasStarted || !event.available_seats}
                />
                <button
                  type="button"
                  aria-label="Add ticket"
                  className="outlineBtn"
                  disabled={busy || hasStarted || !valid || tickets >= event.available_seats}
                  onClick={() => setQuantity(String(tickets + 1))}
                >
                  +
                </button>
              </div>
              {!valid && event.available_seats > 0 && (
                <p role="alert">Choose a whole number from 1 to {event.available_seats}.</p>
              )}
              {valid && (
                <p aria-live="polite" className="font-semibold">
                  Estimated total {bookingPrice(event.ticket_price, tickets)}
                </p>
              )}
              <p className="text-sm text-white/70">
                Scene confirms the final price and availability when you submit.
              </p>
            </>
          )}
          <button disabled={busy || (!pending && (!valid || hasStarted))} className="btn">
            {busy ? 'Booking…' : pending ? 'Retry booking' : 'Confirm demo booking'}
          </button>
        </form>
      )}
    </section>
  );
}
