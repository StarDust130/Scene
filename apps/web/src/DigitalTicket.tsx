import { useEffect, useState } from 'react';
import { Brand, Dialog } from './Ui';
import { Cover } from './Movies';
import { downloadTicket, ticketDetails, ticketDisclaimer, ticketPayload } from './ticket';
import type { Booking } from './bookings';

export function TicketActions({ booking }: { booking: Booking }) {
  const [open, show] = useState(false);
  const [qr, setQr] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const artwork = booking.poster_url || '/art/' + (booking.event.category || 'movie') + '.svg';
  const reference = ticketPayload(booking);
  useEffect(() => {
    if (!open) return;
    let active = true;
    import('qrcode')
      .then(({ toDataURL }) => toDataURL(reference, { width: 240 }))
      .then((value) => {
        if (active) setQr(value);
      })
      .catch(() => {
        if (active) setMessage('QR unavailable. Use the booking reference.');
      });
    return () => {
      active = false;
    };
  }, [open, reference]);

  async function download() {
    setBusy(true);
    setMessage('');
    try {
      await downloadTicket(booking, artwork);
    } catch {
      setMessage('Could not download the ticket. Try printing it instead.');
    } finally {
      setBusy(false);
    }
  }

  async function share() {
    try {
      await navigator.share({
        title: 'Scene demo ticket',
        text: [booking.event.name, booking.status, ticketDisclaimer].join('\n'),
      });
    } catch (error) {
      if (!(error instanceof DOMException && error.name === 'AbortError')) {
        setMessage('Sharing is unavailable. Copy the reference instead.');
      }
    }
  }

  return (
    <div className="stack">
      <div className="row">
        <button className="btn" onClick={() => show(true)}>
          View ticket
        </button>
        <button className="outlineBtn" disabled={busy} onClick={() => void download()}>
          {busy ? 'Preparing PDF…' : 'Download ticket'}
        </button>
      </div>
      {open && (
        <Dialog title="Digital ticket" close={() => show(false)}>
          <article className="digital-ticket" data-status={booking.status}>
            <div className="ticket-brand">
              <Brand />
              <strong>{booking.status}</strong>
            </div>
            <div className="ticket-body">
              <Cover movie={{ title: booking.event.name, poster: artwork }} />
              <div>
                {ticketDetails(booking)
                  .slice(0, -2)
                  .map((line, i) => (i === 0 ? <h3 key={i}>{line}</h3> : <p key={i}>{line}</p>))}
              </div>
            </div>
            <div className="ticket-tear">
              {qr && <img src={qr} alt="QR code for the booking reference" width="116" height="116" />}
              <strong>{ticketDisclaimer}</strong>
            </div>
          </article>
          <div className="row ticket-tools">
            <button className="outlineBtn" disabled={!qr} onClick={() => window.print()}>
              Print ticket
            </button>
            <button
              className="outlineBtn"
              onClick={() => {
                if (!navigator.clipboard) {
                  setMessage('Select and copy the reference shown on the ticket.');
                  return;
                }
                void navigator.clipboard.writeText(reference).then(
                  () => setMessage('Booking reference copied.'),
                  () => setMessage('Select and copy the reference shown on the ticket.'),
                );
              }}
            >
              Copy booking reference
            </button>
            {typeof navigator.share === 'function' && (
              <button className="outlineBtn" onClick={() => void share()}>
                Share summary
              </button>
            )}
          </div>
          {message && (
            <p className="note" role="status">
              {message}
            </p>
          )}
        </Dialog>
      )}
      {!open && message && (
        <p className="note" role="status">
          {message}
        </p>
      )}
    </div>
  );
}
