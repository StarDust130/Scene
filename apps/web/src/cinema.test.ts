import { expect, test } from 'vitest';
import { centres, distance, locate } from './cinema';
test('only suggests a supported city for a reliable match', () => {
  expect(locate(centres.Mumbai, 40)).toBe('Mumbai');
  expect(locate(centres.Delhi, 8000)).toBeUndefined();
  expect(locate({ lat: 18.52, lon: 73.85 }, 30)).toBeUndefined();
  expect(distance(centres.Bengaluru, centres.Bengaluru)).toBe(0);
});
