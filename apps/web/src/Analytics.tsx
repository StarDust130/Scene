import { useState } from 'react';
import { bookingPrice } from './bookings';
import { eventTime, useEventsResource } from './events';
import { Failure } from './Ui';

type Ranked = { id?: string; label: string; tickets: number };
type Report = {
  today: string;
  totals: { confirmed: number; tickets: number; cancelled: number; value: string };
  demo: { bookings: number; tickets: number; value: string };
  inventory: {
    events: number;
    screenings: number;
    capacity: number;
    available: number;
    blocked: number;
    cinemas: number;
  };
  activity: { day: string; bookings: number; tickets: number; demo: number }[];
  categories: Ranked[];
  movies: Ranked[];
  recent: {
    name: string;
    status: string;
    tickets: number;
    value: string;
    booked_at: string;
    is_demo: boolean;
  }[];
};

function Breakdown({ title, items }: { title: string; items: Ranked[] }) {
  return (
    <section className="analytics-panel stack">
      <h3>{title}</h3>
      {items.length ? (
        <ul>
          {items.map(({ id, label, tickets }) => (
            <li key={id ?? label}>
              <div className="row justify-between">
                <span>{label}</span>
                <strong>{tickets}</strong>
              </div>
              <meter
                aria-label={label + ' confirmed tickets'}
                value={tickets}
                max={Math.max(...items.map((item) => item.tickets))}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="note">No confirmed tickets in this period.</p>
      )}
    </section>
  );
}

export function Analytics({ token, onUnauthorized }: { token: string; onUnauthorized: () => void }) {
  const [days, choose] = useState('30');
  const [version, retry] = useState(0);
  const result = useEventsResource<Report>(
    '/cinema/analytics?days=' + days,
    token,
    version,
    onUnauthorized,
  );
  const data = result?.data;
  const inventory = data?.inventory;
  const reserved = inventory ? inventory.capacity - inventory.available - inventory.blocked : 0;
  const bookable = inventory ? inventory.capacity - inventory.blocked : 0;
  const maximum = Math.max(1, ...(data?.activity.map((d) => d.bookings) ?? []));
  const end = Date.parse(data?.today ?? '1970-01-01');
  const points = Array.from({ length: Number(days) + 1 }, (_, i) => {
    const date = new Date(end - (Number(days) - i) * 86400000).toISOString().slice(0, 10);
    const count = data?.activity.find((row) => row.day === date)?.bookings ?? 0;
    return `${(i * 600) / Number(days)},${126 - (count * 108) / maximum}`;
  }).join(' ');
  return (
    <section className="stack">
      <label className="analytics-filter">
        Booking period
        <select value={days} onChange={(e) => choose(e.target.value)}>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </select>
      </label>
      {!result && <p role="status">Loading analytics…</p>}
      {result?.error && <Failure error={result.error} retry={() => retry(version + 1)} />}
      {data && inventory && (
        <>
          <dl className="metrics">
            {Object.entries({
              'Confirmed bookings': data.totals.confirmed,
              'Confirmed tickets': data.totals.tickets,
              'Cancelled bookings': data.totals.cancelled,
              'Confirmed reservation value': bookingPrice(data.totals.value),
              'Active cinemas': inventory.cinemas,
              'Upcoming events': inventory.events,
              'Upcoming screenings': inventory.screenings,
              'Remaining seats': inventory.available,
            }).map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value.toLocaleString('en-IN')}</dd>
              </div>
            ))}
          </dl>
          <div className="analytics-grid">
            <section className="analytics-panel stack">
              <h3>Confirmed booking activity</h3>
              {data.activity.length ? (
                <>
                  <svg
                    viewBox="0 0 600 135"
                    role="img"
                    aria-label="Daily confirmed bookings, from earliest date to today"
                  >
                    <path d="M0 126H600M0 72H600M0 18H600" stroke="var(--line)" />
                    <polyline
                      points={points}
                      fill="none"
                      stroke="var(--lime)"
                      strokeWidth="3"
                      vectorEffect="non-scaling-stroke"
                    />
                  </svg>
                  <details>
                    <summary>View daily counts</summary>
                    <ul>
                      {data.activity.map((d) => (
                        <li key={d.day}>
                          {d.day} · {d.bookings} confirmed, {d.demo} reviewer demo
                        </li>
                      ))}
                    </ul>
                  </details>
                </>
              ) : (
                <p className="note">No confirmed bookings in this period.</p>
              )}
            </section>
            <section className="analytics-panel stack">
              <h3>Upcoming inventory</h3>
              <strong>{bookable > 0 ? Math.round((reserved * 100) / bookable) : 0}% reserved</strong>
              <meter
                aria-label="Upcoming bookable seats reserved"
                value={reserved}
                max={bookable || 1}
              />
              <p>
                {reserved} reserved · {inventory.available} available · {inventory.blocked} simulated
                blocks
              </p>
              <p className="note">
                Reviewer demo accounts hold {data.demo.bookings} confirmed bookings in this period for{' '}
                {data.demo.tickets} tickets ({bookingPrice(data.demo.value)} reservation value). Other
                accounts hold {data.totals.confirmed - data.demo.bookings}.
              </p>
            </section>
            <Breakdown title="Event categories by confirmed tickets" items={data.categories} />
            <Breakdown title="Movies by confirmed tickets" items={data.movies} />
          </div>
          <section className="analytics-panel stack">
            <h3>Recent booking activity</h3>
            {data.recent.length ? (
              <div className="analytics-table">
                <table>
                  <thead>
                    <tr>
                      <th>Event</th>
                      <th>Booked at (IST)</th>
                      <th>Status</th>
                      <th>Account</th>
                      <th>Tickets</th>
                      <th>Reservation value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent.map((entry, i) => (
                      <tr key={i}>
                        <td>{entry.name}</td>
                        <td>{eventTime.format(new Date(entry.booked_at))}</td>
                        <td className="capitalize">{entry.status}</td>
                        <td>{entry.is_demo ? 'Reviewer demo' : 'Customer'}</td>
                        <td>{entry.tickets}</td>
                        <td>{entry.status === 'confirmed' ? bookingPrice(entry.value) : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="note">No booking activity in this period.</p>
            )}
          </section>
        </>
      )}
    </section>
  );
}
