import type { Booking } from './bookings';
import { bookingPrice } from './bookings';
import { eventTime } from './events';

export function ticketPayload(booking: Pick<Booking, 'id'>) {
  return booking.id;
}

export const ticketDisclaimer = 'Demo reservation · Not valid for admission';

export function ticketDetails(booking: Booking) {
  return [
    booking.event.name,
    [booking.event.venue, booking.event.city, booking.screen].filter(Boolean).join(' · '),
    eventTime.format(new Date(booking.event.starts_at)) + ' IST',
    ...(booking.seat_labels?.length ? ['Seats: ' + booking.seat_labels.join(', ')] : []),
    `${booking.tickets} ticket(s) · Total ${bookingPrice(booking.total_price)}`,
    'Reference: ' + booking.id,
    booking.status === 'cancelled' ? 'Cancelled' : 'Confirmed',
    ticketDisclaimer,
  ];
}

async function loadArtwork(src: string) {
  try {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.src = src;
    await img.decode();
    return img;
  } catch {
    return undefined;
  }
}

export async function downloadTicket(booking: Booking, artwork: string) {
  const [{ jsPDF }, qr] = await Promise.all([import('jspdf'), import('qrcode')]);
  const [logo, poster, code] = await Promise.all([
    loadArtwork('/logo.png'),
    loadArtwork(artwork).then((img) => img ?? loadArtwork('/art/movie.svg')),
    qr.toDataURL(ticketPayload(booking), { width: 240 }),
  ]);
  const pdf = new jsPDF({ compress: true });
  // Browser-rendered text preserves the rupee symbol and multilingual event names.
  const canvas = document.createElement('canvas');
  canvas.width = 1080;
  canvas.height = 86;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  function placeImage(img: HTMLImageElement | undefined, x: number, y: number, w: number, h: number) {
    if (!img) return;
    const buffer = document.createElement('canvas');
    const width = img.naturalWidth || 740;
    const height = img.naturalHeight || 400;
    const resolution = Math.min(1, 540 / Math.max(width, height));
    buffer.width = Math.max(1, Math.round(width * resolution));
    buffer.height = Math.max(1, Math.round(height * resolution));
    buffer.getContext('2d')?.drawImage(img, 0, 0, buffer.width, buffer.height);
    const scale = Math.min(w / buffer.width, h / buffer.height);
    pdf.addImage(buffer, 'PNG', x, y, buffer.width * scale, buffer.height * scale);
  }

  placeImage(logo, 15, 12, 12, 12);
  pdf.setFontSize(20).text('Scene', 30, 21);
  placeImage(poster, 15, 30, 80, 54);
  pdf.addImage(code, 'PNG', 145, 30, 50, 50);
  pdf.setLineDashPattern([1, 2], 0).line(15, 89, 195, 89);
  let y = 98;
  for (const [i, line] of ticketDetails(booking).entries()) {
    ctx.font = i === 0 ? 'bold 44px sans-serif' : '32px sans-serif';
    const lines: string[] = [];
    let part = '';
    for (const char of line) {
      if (ctx.measureText(part + char).width > canvas.width - 12) {
        lines.push(part);
        part = '';
      }
      part += char;
    }
    lines.push(part);
    for (const text of lines) {
      if (y > 276) {
        pdf.addPage();
        y = 15;
      }
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = '#171919';
      ctx.fillText(text, 0, 50);
      pdf.addImage(canvas, 'PNG', 15, y, 180, 14.33, undefined, 'FAST');
      y += 9;
    }
    y += 3;
  }
  pdf.save(`scene-${booking.id}.pdf`);
}
