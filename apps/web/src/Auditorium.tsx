import { RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { bookingPrice } from './bookings';
import { Cover } from './Movies';
import { eventTime, type SceneEvent, type Chair } from './events';

function ChairIcon({
  number,
  selected,
  booked,
}: {
  number?: number;
  selected?: boolean;
  booked?: boolean;
}) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 40 40"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinejoin="round"
    >
      <path className="upholstery" d="M6 26V11Q6 5 13 5H27Q34 5 34 11V26Z" />
      <path d="M7 21Q5 18 2 20L3 31Q3 34 7 34H33Q37 34 37 31L38 20Q35 18 33 21L31 28H9Z" />
      <path className="upholstery" d="M8 26Q8 23 12 23H28Q32 23 32 26V30H8Z" />
      <path d="M9 35V37M31 35V37" />
      {booked ? (
        <path strokeWidth="2.6" d="M16 11L24 19M24 11L16 19" />
      ) : selected ? (
        <path stroke="#151512" strokeWidth="2.6" d="M14 15L18 19L26 10" />
      ) : (
        <text
          x="20"
          y="19"
          stroke="none"
          fill="currentColor"
          textAnchor="middle"
          fontWeight="700"
          fontSize="13"
        >
          {number}
        </text>
      )}
    </svg>
  );
}
type Props = {
  event: SceneEvent;
  chosen: Chair[];
  toggle: (id: string) => void;
  refresh: () => void;
  review: () => void;
  expired: boolean;
  demo?: boolean;
};
export function Auditorium({ event, chosen, toggle, refresh, review, expired, demo }: Props) {
  const room = event.seating!;
  const rows = new Map<string, Chair[]>();
  for (const chair of room.seats) {
    if (!rows.has(chair.row)) rows.set(chair.row, []);
    rows.get(chair.row)!.push(chair);
  }
  const unit = bookingPrice(event.ticket_price);
  return (
    <>
      <div className="roomHead">
        <div>
          <p className="kicker">
            {room.screen} · {room.language} · {room.presentation}
          </p>
          <h1>{event.name}</h1>
          <p>
            {event.venue}, {event.city} · {eventTime.format(new Date(event.starts_at))} IST
          </p>
        </div>
        <button type="button" className="outlineBtn" onClick={refresh}>
          <RefreshCw size={16} /> Refresh seats
        </button>
      </div>
      <div className="auditorium">
        <div className="hall">
          <div className="projection">
            <svg aria-hidden viewBox="0 0 640 54" preserveAspectRatio="none">
              <path d="M8 36 Q320 -14 632 36" stroke="#fffbe9" strokeWidth="5" fill="none" />
            </svg>
            <p className="kicker">Screen this way</p>
          </div>
          <div
            className="pan"
            role="region"
            aria-label="Seat map, scroll horizontally for more seats"
            tabIndex={0}
          >
            <div className="seatMap">
              {Array.from(rows, ([row, seats]) => (
                <div key={row} className="seatRow">
                  <b>{row}</b>
                  {seats.map((s, i) => {
                    const selected = chosen.some((c) => c.id === s.id);
                    return (
                      <button
                        key={s.id}
                        type="button"
                        disabled={s.booked || expired}
                        className={'chair ' + (i && seats[i - 1].block !== s.block ? 'aisle' : '')}
                        aria-pressed={selected}
                        aria-label={`Row ${row}, seat ${s.number}, ${s.booked ? 'booked' : selected ? 'selected' : 'available'}, ${unit}`}
                        onClick={() => toggle(s.id)}
                      >
                        <ChairIcon booked={s.booked} number={s.number} selected={selected} />
                      </button>
                    );
                  })}
                  <b>{row}</b>
                </div>
              ))}
            </div>
          </div>
          <div className="legend">
            <span>
              <ChairIcon number={1} />
              Available
            </span>
            <span>
              <ChairIcon selected />
              Selected
            </span>
            <span>
              <ChairIcon booked />
              Unavailable
            </span>
          </div>
        </div>
        <aside className="selection stack">
          <div className="row justify-between">
            <strong>{unit} each</strong>
            <span>
              {expired
                ? 'Started'
                : event.available_seats
                  ? event.available_seats + ' available'
                  : 'Sold out'}
            </span>
          </div>
          <div aria-live="polite">
            <p className="kicker">{chosen.length ? chosen.length + ' selected' : 'Choose seats'}</p>
            <h3>{chosen.map((s) => s.label).join(', ') || '—'}</h3>
          </div>
          <div className="row justify-between">
            <span>Estimated total</span>
            <strong>{bookingPrice(event.ticket_price, chosen.length)}</strong>
          </div>
          <p className="note">
            Demo only. Seats are confirmed when you finish booking.{demo && ' Reviewer limits apply.'}
          </p>
          <button type="button" disabled={!chosen.length || expired} className="btn" onClick={review}>
            Continue
          </button>
        </aside>
      </div>
      <p className="note">
        Simulated layout, occupancy and showtime ·{' '}
        <a className="underline" href="https://www.openstreetmap.org/copyright">
          © OpenStreetMap contributors
        </a>{' '}
        · <Link to={'/movies/' + room.movie_id}>Change showtime</Link>
      </p>
    </>
  );
}
export function Summary({
  event,
  chosen,
  change,
}: {
  event: SceneEvent;
  chosen: Chair[];
  change: () => void;
}) {
  return (
    <div className="order">
      <Cover movie={{ title: event.name, poster: event.poster_url || undefined }} />
      <div className="stack">
        <p className="kicker">Review your seats</p>
        <h2>{event.name}</h2>
        <p>
          {event.venue}, {event.city} · {event.seating?.screen}
        </p>
        <p>{eventTime.format(new Date(event.starts_at))} IST</p>
        <h3>{chosen.map((s) => s.label).join(', ')}</h3>
        <p>
          {chosen.length} × {bookingPrice(event.ticket_price)}
        </p>
        <strong>Estimated total {bookingPrice(event.ticket_price, chosen.length)}</strong>
        <p className="note">Simulated screening. No payment or admission. Your selection is not held.</p>
        <button type="button" className="outlineBtn" onClick={change}>
          Change seats
        </button>
      </div>
    </div>
  );
}
