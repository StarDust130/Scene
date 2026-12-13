import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, apiRequest } from './auth';
import { bookingPrice, useBookingClock, type BookingPage } from './bookings';
import { action, Pagination, secondary } from './EventCatalogue';
import { eventTime, useEventsResource } from './events';

const pageSize = 12;

export function MyBookings({ token, onUnauthorized }: {
  token: string;
  onUnauthorized: () => void;
}) {
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [confirming, setConfirming] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const submitting = useRef(false);
  const now = useBookingClock();
  const result = useEventsResource<BookingPage>(
    `/bookings/me?limit=${pageSize}&offset=${offset}`, token, version, onUnauthorized,
  );

  async function cancel(id: string) {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setSuccess('');
    setError('');
    try {
      await apiRequest(`/bookings/${id}/cancel`, token, 'POST');
      setSuccess('Booking cancelled.');
      setVersion(current => current + 1);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        onUnauthorized();
        return;
      }
      setError(failure instanceof Error ? failure.message : 'Unable to cancel your booking.');
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) {
        setVersion(current => current + 1);
      }
    } finally {
      submitting.current = false;
      setBusy(false);
      setConfirming(undefined);
    }
  }

  return <>
    <h2 className="mb-5 text-3xl font-bold md:text-5xl">My Bookings</h2>
    {success && <p role="status" className="mb-4 text-[#d8fa68]">{success}</p>}
    {error && <p role="alert" className="mb-4 text-[#ffb9a7]">{error}</p>}
    {!result && <p role="status">Loading bookings…</p>}
    {result?.error && <p role="alert">{result.error} <button className="underline" onClick={() => setVersion(current => current + 1)}>Retry</button></p>}
    {result?.data && <>
      {!result.data.items.length && <p>You have no bookings yet. <Link to="/" className="underline">Discover events</Link></p>}
      <ul className="grid gap-4">
        {result.data.items.map(booking => {
          const upcoming = Date.parse(booking.event.starts_at) > now;
          const canCancel = upcoming && booking.can_cancel;
          return <li key={booking.id} className="grid gap-3 rounded-xl border border-white/15 p-5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h3 className="text-xl font-bold">{booking.event.name}</h3>
              <p className={booking.status === 'confirmed' ? 'text-[#d8fa68]' : 'text-white/65'}>
                {booking.status === 'confirmed' ? 'Confirmed' : booking.cancellation_reason === 'demo_expired' ? 'Cancelled · Demo expired' : 'Cancelled'}
              </p>
            </div>
            <p>{booking.event.venue}, {booking.event.city} · {upcoming ? 'Upcoming' : 'Past event'}{booking.event.archived_at && ' · Archived'}</p>
            <time dateTime={booking.event.starts_at}>{eventTime.format(new Date(booking.event.starts_at))} IST</time>
            <p>{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} · {bookingPrice(booking.unit_price)} per ticket</p>
            <p className="font-semibold">Total {bookingPrice(booking.total_price)}</p>
            <p className="break-words text-sm text-white/70">Booking reference {booking.id}</p>
            {booking.cancelled_at && <p className="text-sm text-white/70">Cancelled {eventTime.format(new Date(booking.cancelled_at))} IST</p>}
            {canCancel && (confirming === booking.id ? <div className="flex flex-wrap items-center gap-3">
              <p>Cancel this booking?</p>
              <button className={action} disabled={busy} onClick={() => void cancel(booking.id)}>{busy ? 'Cancelling…' : 'Confirm cancellation'}</button>
              <button className={secondary} disabled={busy} onClick={() => setConfirming(undefined)}>Keep booking</button>
            </div> : <button className={`${secondary} w-fit`} disabled={busy} onClick={() => {
              setConfirming(booking.id);
              setError('');
              setSuccess('');
            }}>Cancel booking</button>)}
          </li>;
        })}
      </ul>
      <Pagination offset={offset} size={pageSize} total={result.data.total} onPage={setOffset} />
    </>}
  </>;
}
