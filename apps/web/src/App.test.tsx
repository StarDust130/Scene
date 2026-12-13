import '@testing-library/jest-dom/vitest';
import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import App from './App';

test('the frontend foundation renders', () => {
  render(<App />);
  expect(screen.getByRole('heading', { name: 'scene.' })).toBeInTheDocument();
});
