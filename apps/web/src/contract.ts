import { z } from 'zod';
const date = z.string().refine((value) => Number.isFinite(Date.parse(value)));
const price = z.string().regex(/^\d+(\.\d{1,2})?$/);
const info = z.object({ name: z.string(), city: z.string(), venue: z.string(), starts_at: date });
const event = info.extend({
  seating: z
    .object({
      screen: z.string(),
      movie_id: z.string(),
      language: z.string(),
      presentation: z.string(),
      seats: z.array(
        z.object({
          id: z.string(),
          row: z.string(),
          number: z.number().int(),
          block: z.number().int(),
          label: z.string(),
          booked: z.boolean(),
        }),
      ),
    })
    .nullish(),
  id: z.string().min(1),
  code: z.string(),
  is_simulated: z.boolean(),
  poster_url: z.string().nullable(),
  banner_url: z.string().nullable(),
  description: z.string(),
  ticket_price: price,
  capacity: z.number().int(),
  available_seats: z.number().int(),
  category: z.enum(['movie', 'theatre', 'concert', 'comedy', 'conference', 'sports']),
});
const booking = z.object({
  seat_labels: z.array(z.string()).optional(),
  seat_ids: z.array(z.string()).optional(),
  screen: z.string().nullish(),
  poster_url: z.string().nullish(),
  id: z.string(),
  event_id: z.string(),
  event: info,
  status: z.enum(['confirmed', 'cancelled']),
  tickets: z.number().int().positive(),
  total_price: price,
  unit_price: price,
  booked_at: date,
  can_cancel: z.boolean(),
  expires_at: date.nullish(),
  cancelled_at: date.nullish(),
});
const page = (item: z.ZodType) =>
  z.object({ items: z.array(item), total: z.number().int().nonnegative() });
const events = page(event),
  history = page(booking);
const profile = z.object({
  id: z.string().min(1),
  role: z.enum(['admin', 'customer']),
  name: z.string(),
  email: z.string().nullable(),
  is_demo: z.boolean().optional(),
});
const access = z.object({ access_token: z.string().min(1) });
const enabled = z.object({ enabled: z.boolean() });
const cancelled = booking.extend({ status: z.literal('cancelled') });

function schemaFor(base: string) {
  switch (base) {
    case '/events/search':
      return events;
    case '/bookings/me':
      return history;
    case '/auth/me':
    case '/auth/register':
      return profile;
    case '/auth/login':
    case '/auth/demo':
    case '/auth/phone/verify':
      return access;
    case '/auth/phone/status':
    case '/auth/demo/status':
      return enabled;
  }
  if (base.endsWith('/book')) return booking;
  if (base.endsWith('/cancel')) return cancelled;
  if (base.startsWith('/events')) return event;
}

export function validate(path: string, data: unknown) {
  const schema = schemaFor(path.split('?')[0]);
  if (!data || (schema && !schema.safeParse(data).success)) throw new Error('Unexpected response');
}
