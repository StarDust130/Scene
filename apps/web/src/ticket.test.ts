import { expect, test } from 'vitest';
import { ticketPayload } from './ticket';

test('ticket QR contains only the opaque reference', () => {
  expect(ticketPayload({ id: 'opaque-reference' })).toBe('opaque-reference');
});
