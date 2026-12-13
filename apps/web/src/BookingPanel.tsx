import { useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, apiRequest } from './auth';
import { bookingPrice, useBookingClock, type Booking } from './bookings';
import type { SceneEvent } from './events';

export function BookingPanel({ event, eventId, userId, demo, token, refresh, onUnauthorized }: {
  event?: SceneEvent;
  eventId: string;
  userId: string;
  demo?: boolean;
  token: string;
  refresh: () => void;
  onUnauthorized: () => void;
}) {
  const storageKey = `scene.booking.${userId}.${eventId}`;
  const [pending, setPending] = useState<{ key: string; tickets: number } | null>(() => {
    const saved = sessionStorage.getItem(storageKey);
    try { return saved ? JSON.parse(saved) : null; } catch { return null; }
  });
  const [quantity, setQuantity] = useState('1');
  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState<Booking>();
  const [error, setError] = useState('');
  const submitting = useRef(false);
  const now = useBookingClock();
  const tickets = Number(quantity);
  const hasStarted = !!event && Date.parse(event.starts_at) <= now;
  const valid = !!event && /^[1-9][0-9]*$/.test(quantity) && tickets <= event.available_seats;

  async function submit(formEvent: FormEvent<HTMLFormElement>) {
    formEvent.preventDefault();
    if (submitting.current || (!pending && (!event || !valid || Date.parse(event.starts_at) <= Date.now()))) return;
    const attempt = pending ?? { key: crypto.randomUUID(), tickets };
    sessionStorage.setItem(storageKey, JSON.stringify(attempt));
    setPending(attempt);
    submitting.current = true;
    setBusy(true);
    setConfirmation(undefined);
    setError('');
    try {
      setConfirmation(await apiRequest<Booking>(`/events/${eventId}/book`, token, 'POST', { tickets: attempt.tickets }, { 'Idempotency-Key': attempt.key }));
      sessionStorage.removeItem(storageKey);
      setPending(null);
      setQuantity('1');
      refresh();
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        onUnauthorized();
        return;
      }
      if (failure instanceof ApiError && failure.status >= 400 && failure.status < 500) {
        sessionStorage.removeItem(storageKey);
        setPending(null);
      }
      setError(failure instanceof ApiError ? failure.message : 'Unable to confirm the booking. Check My Bookings before trying again.');
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) refresh();
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  if (!event && !confirmation && !error && !pending) return null;
  return <section className="mt-6 grid gap-4 rounded-2xl border border-white/15 bg-white/5 p-5 sm:p-6">
    {confirmation && <div role="status" className="grid gap-2 break-words">
      <h3 className="text-xl font-bold text-[#d8fa68]">{confirmation.status === 'cancelled' ? 'Booking already cancelled' : 'Booking confirmed'}</h3>
      <p>{confirmation.event.name}</p>
      <p>{confirmation.tickets} {confirmation.tickets === 1 ? 'ticket' : 'tickets'} · {bookingPrice(confirmation.total_price)} final total</p>
      <p className="text-sm text-white/70">Booking reference <span className="block font-mono">{confirmation.id}</span></p>
      {confirmation.expires_at && confirmation.status === 'confirmed' &&
        <p>Expires {new Date(confirmation.expires_at).toLocaleString()} if the event has not started.</p>}
      <p className="text-sm text-white/70">Demo booking. No payment was taken and this is not valid for admission.</p>
      <Link className="w-fit underline" to="/bookings">My Bookings</Link>
    </div>}
    {error && <p role="alert" className="text-[#ffb9a7]">{error}</p>}
    {(event || pending) && <form onSubmit={submit} className="grid gap-3">
      <h3 className="text-xl font-bold">Reserve tickets</h3>
      {demo && <p className="text-sm text-white/70">Reviewer accounts have limited, temporary reservations to keep seats available for other customers.</p>}
      {pending && <p>Retry the pending reservation for {pending.tickets} tickets.</p>}
      {!pending && event && <>
      {hasStarted && <p>This event has already started.</p>}
      <label className="w-28">Tickets<input type="number" required min="1" max={event.available_seats} step="1"
        value={quantity} onChange={change => setQuantity(change.target.value)}
        disabled={busy || hasStarted || !event.available_seats} /></label>
      {valid && <p className="font-semibold">Estimated total {bookingPrice(event.ticket_price, tickets)}</p>}
      <p className="text-sm text-white/70">Scene confirms the final price and availability when you submit.</p>
      </>}
      <button disabled={busy || (!pending && (!valid || hasStarted))}
        className="w-fit rounded-lg bg-[#d8fa68] px-4 py-2 font-semibold text-[#171713] disabled:opacity-50">
        {busy ? 'Booking…' : pending ? 'Retry booking' : 'Confirm demo booking'}
      </button>
    </form>}
  </section>;
}
