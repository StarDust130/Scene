import { useState, type FormEvent } from 'react';
import { Search, SlidersHorizontal } from 'lucide-react';
import { categories } from './events';
import { Dialog } from './Ui';

export function EventFilters({
  query,
  onApply,
  movies = false,
  city = '',
}: {
  query: string;
  onApply: (query: string) => void;
  movies?: boolean;
  city?: string;
}) {
  const params = new URLSearchParams(query);
  const [name, setName] = useState(params.get('name') ?? '');
  const [open, toggle] = useState(false);
  const [error, fail] = useState('');
  function apply(form?: FormData) {
    const next = new URLSearchParams(params);
    if (form)
      for (const [key, input] of form) {
        const value = String(input).trim();
        if (!value) next.delete(key);
        else
          next.set(
            key,
            value +
              (key === 'from_date'
                ? 'T00:00:00+05:30'
                : key === 'to_date'
                  ? 'T23:59:59.999999+05:30'
                  : ''),
          );
      }
    if (name.trim()) next.set('name', name.trim());
    else next.delete('name');
    if (next.has('to_date') && (next.get('from_date') || '') > next.get('to_date')!)
      return fail('Start date must be on or before the end date.');
    if (next.has('max_price') && Number(next.get('min_price')) > Number(next.get('max_price')))
      return fail('Minimum price cannot exceed maximum price.');
    toggle(false);
    setName(name.trim());
    onApply(next.toString());
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    apply(new FormData(e.currentTarget));
  }
  return (
    <div className="stack">
      <div className="row tools">
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            apply();
          }}
        >
          <input
            type="search"
            maxLength={160}
            aria-label="Search events"
            placeholder="Search movies and events"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <button aria-label="Search catalogue" className="icon">
            <Search size={20} />
          </button>
        </form>
        <button
          className="outlineBtn"
          onClick={() => {
            fail('');
            toggle(true);
          }}
        >
          <SlidersHorizontal size={17} />
          Filters
        </button>
      </div>
      {params.size > 0 && (
        <div className="row note">
          {Array.from(params, ([key, value]) => (
            <span key={key}>
              {key.replace('_', ' ')} · {key.endsWith('_date') ? value.slice(0, 10) : value}
            </span>
          ))}
          <button
            className="underline"
            onClick={() => {
              setName('');
              onApply('');
            }}
          >
            Reset filters
          </button>
        </div>
      )}
      {open && (
        <Dialog title="Filters" close={() => toggle(false)}>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
            {!movies && (
              <label>
                Category
                <select name="category" defaultValue={params.get('category') || ''}>
                  <option value="">All categories</option>
                  {categories.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
            )}
            {!city && (
              <label>
                City
                <input name="city" maxLength={80} defaultValue={params.get('city') || ''} />
              </label>
            )}
            <label className="sm:col-span-2">
              Venue
              <input name="venue" maxLength={160} defaultValue={params.get('venue') || ''} />
            </label>
            {['from_date', 'to_date', 'min_price', 'max_price'].map((key, i) => (
              <label key={key}>
                {['From date (IST)', 'To date (IST)', 'Minimum price', 'Maximum price'][i]}
                <input
                  name={key}
                  type={i < 2 ? 'date' : 'number'}
                  {...(i < 2 ? {} : { min: 0, step: 0.01, max: 99999999.99 })}
                  defaultValue={i < 2 ? params.get(key)?.slice(0, 10) : params.get(key) || ''}
                />
              </label>
            ))}
            {error && (
              <p role="alert" className="sm:col-span-2">
                {error}
              </p>
            )}
            <button className="btn">Apply filters</button>
            <button
              type="button"
              onClick={() => {
                setName('');
                onApply('');
                toggle(false);
              }}
            >
              Clear
            </button>
          </form>
        </Dialog>
      )}
    </div>
  );
}
