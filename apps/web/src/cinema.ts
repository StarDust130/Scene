export type Movie = {
  india?: string;
  id: string;
  title: string;
  source: string;
  poster?: string;
  poster_source?: string;
  trailer?: string;
  genre?: string;
  language?: string;
  year?: string;
  runtime?: number;
  director?: string;
  actors?: string;
  writer?: string;
  plot?: string;
  rating?: string;
  tomatoes?: string;
  metascore?: string;
  certificate?: string;
  votes?: string;
  country?: string;
  released?: string;
  awards?: string;
  box_office?: string;
  synced_at?: string;
};
export type Cinema = {
  id: string;
  name: string;
  city: string;
  source: string;
  address?: string;
  brand?: string;
  lat: number | null;
  lon: number | null;
  active: boolean;
};
export type Screen = {
  id: string;
  name: string;
  cinema_id: string;
  rows: number;
  blocks: number[];
  active: boolean;
};
export type Show = {
  reserved?: number;
  id: string;
  name: string;
  screen: string;
  screen_id: string;
  movie_id: string;
  starts_at: string;
  capacity: number;
  available_seats: number;
  ticket_price: string;
  venue: string;
  city: string;
  language: string;
  presentation: string;
};
export type Collection = { movies: Movie[]; cinemas: Cinema[]; screens: Screen[]; shows: Show[] };
export type Point = { lat: number; lon: number };
export const centres: Record<string, Point> = {
  Bengaluru: { lat: 12.9716, lon: 77.5946 },
  Delhi: { lat: 28.6315, lon: 77.2167 },
  Mumbai: { lat: 19.076, lon: 72.8777 },
};
export function distance(a: Point, b: Point) {
  const rad = Math.PI / 180;
  return (
    12742 *
    Math.asin(
      Math.sqrt(
        Math.sin(((a.lat - b.lat) * rad) / 2) ** 2 +
          Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((a.lon - b.lon) * rad) / 2) ** 2,
      ),
    )
  );
}
export function locate(point: Point, accuracy: number) {
  if (!Number.isFinite(accuracy) || accuracy > 3000) return;
  return Object.keys(centres).find((city) => distance(point, centres[city]) + accuracy / 1000 <= 24);
}
