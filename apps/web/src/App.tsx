import { useEffect, useState, type FormEvent } from 'react';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { ApiError, authRequest, type User } from './auth';

const sessionKey = 'scene.session';

function AuthPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey));
  const [user, setUser] = useState<User | null>(null);
  const [register, setRegister] = useState(false);
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!token) return;
    let active = true;
    authRequest<User>('me', undefined, token).then((profile) => {
      if (active) setUser(profile);
    }).catch((error: unknown) => {
      if (!active) return;
      sessionStorage.removeItem(sessionKey);
      setToken(null);
      setUser(null);
      setMessage(error instanceof ApiError && error.status === 401
        ? 'Your session expired. Sign in again.' : 'Could not restore your session.');
    });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!token || !user) return;
    let expiry: number;
    try {
      const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
      expiry = Number(JSON.parse(atob(payload)).exp) * 1000;
    } catch {
      expiry = Date.now();
    }
    const timeout = window.setTimeout(() => {
      sessionStorage.removeItem(sessionKey);
      setToken(null);
      setUser(null);
      setMessage('Your session expired. Sign in again.');
    }, Math.max(0, expiry - Date.now()));
    return () => window.clearTimeout(timeout);
  }, [token, user]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const credentials = { email: form.get('email'), password: form.get('password') };
    setMessage('');
    setBusy(true);
    try {
      if (register) await authRequest<User>('register', { ...credentials, name: form.get('name') });
      const session = await authRequest<{ access_token: string }>('login', credentials);
      sessionStorage.setItem(sessionKey, session.access_token);
      setToken(session.access_token);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : 'Could not connect. Try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-dvh bg-[#171713] text-[#f7f6ef] md:grid md:grid-cols-[1fr_1fr]">
      <header className="flex flex-col justify-between bg-[#d8fa68] p-8 text-[#171713] md:p-16">
        <h1 className="text-5xl font-black tracking-tighter">scene.</h1>
        <p className="mt-10 max-w-sm text-3xl font-semibold tracking-tight md:text-6xl">
          Your city.<br />Your people.<br />Your scene.
        </p>
      </header>
      <section className="mx-auto flex w-full max-w-lg flex-col justify-center px-8 py-12">
        {user ? <>
          <h2 className="text-3xl font-semibold">Welcome, {user.name}</h2>
          <nav className="my-5 flex gap-5 underline">
            <Link to="/">Account</Link>
            {user.role === 'admin' && <Link to="/admin">Admin</Link>}
          </nav>
          <Routes>
            <Route path="/admin" element={<p>{user.role === 'admin' ? 'Administrator account' : 'Administrator access is required.'}</p>} />
            <Route path="*" element={<p>{user.email}</p>} />
          </Routes>
          <button className="mt-8 self-start underline" onClick={() => {
            sessionStorage.removeItem(sessionKey);
            setToken(null);
            setUser(null);
          }}>Sign out</button>
        </> : token ? <p role="status">Restoring your session…</p> : <>
          <h2 className="mb-8 text-3xl font-semibold">{register ? 'Create an account' : 'Welcome back'}</h2>
          <form onSubmit={submit} className="grid gap-5">
            {register && <label>Name<input name="name" autoComplete="name" required maxLength={100} /></label>}
            <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
            <label>Password<input name="password" type={visible ? 'text' : 'password'} autoComplete={register ? 'new-password' : 'current-password'} required minLength={register ? 12 : undefined} maxLength={128} /></label>
            <button type="button" aria-pressed={visible} className="w-fit text-sm underline" onClick={() => setVisible(!visible)}>{visible ? 'Hide password' : 'Show password'}</button>
            <button className="rounded-md bg-[#d8fa68] p-3 font-bold text-[#171713] transition-opacity disabled:opacity-60" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
          </form>
          <button className="mt-6 self-start underline" disabled={busy} onClick={() => {
            setRegister(!register);
            setMessage('');
          }}>{register ? 'Back to sign in' : 'Create an account'}</button>
        </>}
        {message && <p className="mt-5 text-[#ffb9a7]" role="alert">{message}</p>}
      </section>
    </main>
  );
}

export default function App() {
  return <BrowserRouter><AuthPage /></BrowserRouter>;
}
