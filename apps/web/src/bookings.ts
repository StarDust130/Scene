import { useEffect, useState } from 'react';
import { money } from './events';

export type Booking = {
  seat_labels?: string[];
  seat_ids?: string[];
  screen?: string | null;
  poster_url?: string | null;
  id: string;
  event_id: string;
  tickets: number;
  unit_price: string;
  total_price: string;
  status: 'confirmed' | 'cancelled';
  booked_at: string;
  cancelled_at: string | null;
  expires_at?: string | null;
  cancellation_reason?: string | null;
  can_cancel: boolean;
  event: {
    name: string;
    category?: string;
    venue: string;
    city: string;
    starts_at: string;
    archived_at: string | null;
  };
};

export type BookingPage = { items: Booking[]; total: number };

export function bookingPrice(amount: string, quantity = 1) {
  const [rupees, fraction = ''] = amount.split('.');
  const paise = (BigInt(rupees) * 100n + BigInt(fraction.padEnd(2, '0'))) * BigInt(quantity);
  return money
    .formatToParts(paise / 100n)
    .map((part) => (part.type === 'fraction' ? (paise % 100n).toString().padStart(2, '0') : part.value))
    .join('');
}

export function useBookingClock() {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}
