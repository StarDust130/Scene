import { TicketActions } from './DigitalTicket';
import { Cover } from './Movies';
import { Art, Dialog, Empty, Failure } from './Ui';
import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, apiRequest } from './auth';
import { bookingPrice, useBookingClock, type BookingPage } from './bookings';
import { Pagination } from './Discovery';
import { eventTime, useEventsResource } from './events';

const pageSize = 12;

export function MyBookings({ token, onUnauthorized }: { token: string; onUnauthorized: () => void }) {
  const [section, pick] = useState('');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [confirming, setConfirming] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const submitting = useRef(false);
  const now = useBookingClock();
  const result = useEventsResource<BookingPage>(
    `/bookings/me?limit=${pageSize}&offset=${offset}${section ? '&section=' + section : ''}`,
    token,
    version,
    onUnauthorized,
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
      setVersion((current) => current + 1);
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) {
        onUnauthorized();
        return;
      }
      setError(
        failure instanceof ApiError
          ? failure.message
          : 'Could not verify cancellation. Reload to check the booking.',
      );
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) {
        setVersion((current) => current + 1);
      }
    } finally {
      submitting.current = false;
      setBusy(false);
      setConfirming(undefined);
    }
  }

  return (
    <>
      <h2 className="mb-5 text-3xl font-bold md:text-5xl">My Bookings</h2>
      <div className="row days mb-6">
        {['', 'upcoming', 'past', 'cancelled'].map((v) => (
          <button
            key={v}
            className="outlineBtn capitalize"
            aria-pressed={section === v}
            onClick={() => {
              pick(v);
              setOffset(0);
            }}
          >
            {v === 'cancelled' ? 'Cancelled tickets' : v || 'All tickets'}
          </button>
        ))}
      </div>
      {success && (
        <div role="status" className="row available">
          <Art name="ticket-lime-pink" size={62} />
          <p>{success}</p>
        </div>
      )}
      {error && (
        <p role="alert" className="mb-4 text-[#ffb9a7]">
          {error}
        </p>
      )}
      {!result && (
        <p role="status" className="skeleton">
          Loading bookings…
        </p>
      )}
      {result?.error && <Failure error={result.error} retry={() => setVersion(version + 1)} />}
      {result?.data && (
        <>
          {!result.data.items.length && (
            <Empty text="You have no bookings yet." art="popcorn-ticket">
              <Link to="/" className="btn">
                Discover events
              </Link>
            </Empty>
          )}
          <ul className="grid gap-4">
            {result.data.items.map((booking) => {
              const upcoming = Date.parse(booking.event.starts_at) > now;
              const canCancel = upcoming && booking.can_cancel;
              return (
                <li key={booking.id} className="stub">
                  <aside>
                    {booking.poster_url ? (
                      <Cover movie={{ title: booking.event.name, poster: booking.poster_url }} />
                    ) : (
                      <Art name={booking.status === 'confirmed' ? 'cinematic-ticket' : 'ticket-dark'} />
                    )}
                    <p className="kicker">Demo ticket</p>
                    <p className="note">No admission</p>
                  </aside>
                  <div className="grid gap-2">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <h3 className="text-xl font-bold">
                        {upcoming && !booking.event.archived_at ? (
                          <Link
                            className="hover:underline"
                            state={{ back: '/bookings' }}
                            to={'/events/' + booking.event_id}
                          >
                            {booking.event.name}
                          </Link>
                        ) : (
                          booking.event.name
                        )}
                      </h3>
                      <p className={booking.status === 'confirmed' ? 'text-[#d8fa68]' : 'text-white/65'}>
                        {booking.status === 'confirmed'
                          ? 'Confirmed'
                          : booking.cancellation_reason === 'demo_expired'
                            ? 'Cancelled · Demo expired'
                            : 'Cancelled'}
                      </p>
                    </div>
                    <p>
                      {booking.event.venue}, {booking.event.city} ·{' '}
                      {upcoming ? 'Upcoming' : 'Past event'}
                      {booking.event.archived_at && ' · Archived'}
                    </p>
                    {booking.screen && (
                      <p className="ticketSeat">
                        {booking.screen} · {booking.status === 'cancelled' ? 'Released seats' : 'Seats'}{' '}
                        · {booking.seat_labels?.join(', ')}
                      </p>
                    )}
                    <time dateTime={booking.event.starts_at}>
                      {eventTime.format(new Date(booking.event.starts_at))} IST
                    </time>
                    <p>
                      {booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} ·{' '}
                      {bookingPrice(booking.unit_price)} per ticket
                    </p>
                    <p className="font-semibold">Total {bookingPrice(booking.total_price)}</p>
                    <div className="break-words text-sm text-white/70">
                      <details>
                        <summary className="cursor-pointer">
                          Booking reference · {booking.id.slice(0, 8).toUpperCase()}
                        </summary>
                        {booking.id}
                      </details>
                    </div>
                    {booking.expires_at && booking.status === 'confirmed' && (
                      <p>
                        Expires {eventTime.format(new Date(booking.expires_at))} IST if the event has not
                        started.
                      </p>
                    )}
                    {booking.cancelled_at && (
                      <p className="text-sm text-white/70">
                        Cancelled {eventTime.format(new Date(booking.cancelled_at))} IST
                      </p>
                    )}
                    <TicketActions booking={booking} />
                    {canCancel &&
                      (confirming === booking.id ? (
                        <Dialog
                          title="Cancel this booking?"
                          busy={busy}
                          close={() => setConfirming(undefined)}
                        >
                          <p>
                            {booking.event.name} · {booking.tickets}{' '}
                            {booking.tickets === 1 ? 'ticket' : 'tickets'}
                          </p>
                          <p className="note mb-4">This releases your tickets and cannot be undone.</p>
                          <div className="row">
                            <button
                              className="btn"
                              disabled={busy}
                              onClick={() => void cancel(booking.id)}
                            >
                              {busy ? 'Cancelling…' : 'Confirm cancellation'}
                            </button>
                            <button
                              className="outlineBtn"
                              disabled={busy}
                              onClick={() => setConfirming(undefined)}
                            >
                              Keep booking
                            </button>
                          </div>
                        </Dialog>
                      ) : (
                        <button
                          className="outlineBtn w-fit"
                          disabled={busy}
                          onClick={() => {
                            setConfirming(booking.id);
                            setError('');
                            setSuccess('');
                          }}
                        >
                          Cancel booking
                        </button>
                      ))}
                  </div>
                </li>
              );
            })}
          </ul>
          <Pagination offset={offset} size={pageSize} total={result.data.total} onPage={setOffset} />
        </>
      )}
    </>
  );
}
