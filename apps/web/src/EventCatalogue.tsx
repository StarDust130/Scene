import { useState, useEffect } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { BookingPanel } from './BookingPanel';
import { Poster, Availability, Context } from './Discovery';
import { useEventsResource, type SceneEvent } from './events';
import { bookingPrice, useBookingClock } from './bookings';
import { Failure } from './Ui';
export function EventDetails({
  token,
  userId,
  demo,
  onUnauthorized,
}: {
  token: string;
  userId: string;
  demo?: boolean;
  onUnauthorized: () => void;
}) {
  const { id } = useParams();
  const [version, setVersion] = useState(0);
  const result = useEventsResource<SceneEvent>(`/events/${id}`, token, version, onUnauthorized);
  const event = result?.data;
  const assigned = !!event?.seating;
  useEffect(() => {
    if (!assigned) return;
    const refresh = () => setVersion((v) => v + 1);
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, [assigned]);
  const now = useBookingClock();
  const { state } = useLocation();
  return (
    <>
      <Link to={state?.back || '/'} className="mb-5 inline-block underline">
        {state?.back === '/bookings'
          ? 'Back to bookings'
          : state?.back?.startsWith('/movies/')
            ? 'Back to showtimes'
            : 'Back to events'}
      </Link>
      {!result && (
        <p role="status" className="skeleton">
          Loading event…
        </p>
      )}
      {result?.error && <Failure error={result.error} retry={() => setVersion(version + 1)} />}
      <div className={assigned ? 'screening' : 'detail'}>
        {event && !assigned && (
          <article className="stack">
            <Poster event={event} banner />
            <p className="kicker">
              {event.category}
              {event.is_simulated && ' · Simulated event'}
            </p>
            <h2>{event.name}</h2>
            <Context event={event} />
            <div className="offer row justify-between">
              <Availability event={event} />
              {event.available_seats > 0 && Date.parse(event.starts_at) > now && (
                <a href="#checkout" className="btn">
                  Select tickets · {bookingPrice(event.ticket_price)}
                </a>
              )}
            </div>
            <p className="whitespace-pre-line">{event.description}</p>
            <p className="note">Demo reservations only. No payment or real admission.</p>
          </article>
        )}
        <BookingPanel
          key={`${userId}:${id}`}
          eventId={id ?? ''}
          userId={userId}
          demo={demo}
          event={event}
          token={token}
          refresh={() => setVersion((current) => current + 1)}
          onUnauthorized={onUnauthorized}
        />
      </div>
    </>
  );
}
