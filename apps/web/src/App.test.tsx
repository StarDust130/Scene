import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';
import App from './App';
afterEach(cleanup);

test('the frontend foundation renders', () => {
  render(<App />);
  expect(screen.getByRole('heading', { name: 'scene.' })).toBeInTheDocument();
});

test('offers an accessible password login form', () => {
  render(<App />);
  expect(screen.getByRole('textbox', { name: 'Email' })).toBeRequired();
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
  expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled();
});
