import {Brand,Art} from './Ui'
import {Eye,EyeOff,Mail,Smartphone,Ticket} from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { AdminEvents } from './AdminEvents';
import { MyBookings } from './MyBookings';
import { EventCatalogue, EventDetails } from './EventCatalogue';
import { ApiError, authRequest, type User } from './auth';

const sessionKey = 'scene.session';
function AuthPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey));
  const [user, setUser] = useState<User | null>(null);
  const [register, setRegister] = useState(false);
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [phoneEnabled, setPhoneEnabled] = useState<boolean | null>(null);
  const [useEmail, setUseEmail] = useState(false);
  const [demoEnabled, setDemoEnabled] = useState(false);
  const [showDemo, setShowDemo] = useState(false);
  const [phone, setPhone] = useState('');
  const [challenge, setChallenge] = useState<string | null>(null);
  const isDemoNumber = demoEnabled && phone === '0000000000';
  const [retryAt, setRetryAt] = useState(0);
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    let active = true;
    authRequest<{ enabled: boolean }>('phone/status').then(({ enabled }) => {
      if (active) setPhoneEnabled(enabled);
    }).catch(() => { if (active) setPhoneEnabled(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    authRequest<{ enabled: boolean }>('demo/status').then(({ enabled }) => {
      if (active) setDemoEnabled(enabled);
    }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  async function submitDemo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setMessage('');
    setBusy(true);
    try {
      const session = await authRequest<{ access_token: string }>('demo', {
        phone: form.get('phone'), code: form.get('code'),
      });
      sessionStorage.setItem(sessionKey, session.access_token);
      setToken(session.access_token);
      setShowDemo(false);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : 'Could not start the demo.');
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000));
      setSeconds(remaining);
      if (!remaining) window.clearInterval(timer);
    }, 250);
    return () => window.clearInterval(timer);
  }, [retryAt]);

  async function sendCode() {
    setBusy(true);
    setMessage('');
    try {
      const result = await authRequest<{ challenge_id: string; resend_after: number }>(
        'phone/send', { phone: '+91' + phone },
      );
      if (!result.challenge_id || typeof result.challenge_id !== 'string' || !Number.isInteger(result.resend_after) || result.resend_after < 0) throw new Error();
      setChallenge(result.challenge_id);
      setSeconds(result.resend_after);
      setRetryAt(Date.now() + result.resend_after * 1000);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : 'Could not send the code. Try again.');
      if (error instanceof ApiError && error.retryAfter > 0) {
        setSeconds(error.retryAfter);
        setRetryAt(Date.now() + error.retryAfter * 1000);
      }
    } finally {
      setBusy(false);
    }
  }

  async function submitPhone(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!challenge) {
      if (isDemoNumber) {
        setMessage('');
        setShowDemo(true);
        return;
      }
      await sendCode();
      return;
    }
    const code = new FormData(event.currentTarget).get('code');
    setBusy(true);
    setMessage('');
    try {
      const session = await authRequest<{ access_token: string }>('phone/verify', {
        challenge_id: challenge, code,
      });
      sessionStorage.setItem(sessionKey, session.access_token);
      setToken(session.access_token);
      setChallenge(null);
      setPhone('');
    } catch (error) {
      setMessage(error instanceof ApiError && error.status === 401 ? 'Incorrect, expired or exhausted code. Check the digits or request a new code when available.' : error instanceof ApiError ? error.message : 'Could not verify the code. Try again.');
    } finally {
      setBusy(false);
    }
  }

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

  const expireSession = useCallback(() => {
    sessionStorage.removeItem(sessionKey);
    setToken(null);
    setUser(null);
    setMessage('Your session expired. Sign in again.');
  }, []);

  useEffect(() => {
    if (!token || !user) return;
    let expiry: number;
    try {
      const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
      expiry = Number(JSON.parse(atob(payload)).exp) * 1000;
    } catch {
      expiry = Date.now();
    }
    const timeout = window.setTimeout(expireSession, Math.max(0, expiry - Date.now()));
    return () => window.clearTimeout(timeout);
  }, [token, user, expireSession]);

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

  if (user && token) return (
    <main className="min-h-dvh bg-[#171713] text-[#f7f6ef]">
      <header className="border-b border-white/15">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-5 px-5 py-5">
          <h1 className="mr-auto text-4xl font-black tracking-tighter text-[#d8fa68]">scene.</h1>
          <Link to="/" className="underline">Discover</Link>
          <Link to="/bookings" className="underline">My Bookings</Link>
          <Link to="/account" className="underline">Account</Link>
          {user.role === 'admin' && <Link to="/admin" className="underline">Admin</Link>}
          <button className="underline" onClick={() => {
            sessionStorage.removeItem(sessionKey);
            setToken(null);
            setUser(null);
          }}>Sign out</button>
        </div>
      </header>
      <section className="mx-auto max-w-6xl px-5 py-8">
        <p className="mb-2 text-sm text-white/70">Welcome, {user.name}</p>
        <p className="mb-5 text-sm text-white/70">{user.is_demo ? 'Demo account' : user.email ?? 'Verified phone account'}</p>
        <Routes>
          <Route path="/admin" element={user.role === 'admin' ? <AdminEvents token={token} /> : <p>Administrator access is required.</p>} />
          <Route path="/events/:id" element={<EventDetails userId={user.id} demo={user.is_demo} token={token} onUnauthorized={expireSession} />} />
          <Route path="/bookings" element={<MyBookings token={token} onUnauthorized={expireSession} />} />
          <Route path="/account" element={<h2 className="text-3xl font-bold">Your account</h2>} />
          <Route path="*" element={<EventCatalogue token={token} />} />
        </Routes>
      </section>
    </main>
  );

  return (
    <main className="welcome">
      <header>
        <h1><Brand/></h1>
        <div className="billboard">
          <p className="display">Your city.<br/>Your people.<br/><em>Your scene.</em></p>
          <Art size={580} name={showDemo?'popcorn-ticket':challenge?'retro-phone-verification':register?'happy-popcorn':'retro-performer-ticket'}/>
        </div>
      </header>
      <section>
        <div className="stack">
        <p className="kicker">{showDemo?'Reviewer access':challenge?'Mobile verification':register && (useEmail || !phoneEnabled)?'Join Scene':'Welcome to Scene'}</p>
        {token ? <p role="status">Restoring your session…</p> : showDemo ? <>
          <h2 >Try Scene</h2>
          <p className="note">Explore with a fresh demo account. No personal details or SMS required. Reservations are temporary, with limits per booking, account and event.</p>
          <p className="mb-5 text-sm">Demo phone: 0000000000<br />OTP: 000000</p>
          <form className="grid gap-5" onSubmit={submitDemo}>
            <label>Demo phone<input name="phone" type="tel" inputMode="numeric" pattern="[0-9]{10}" maxLength={10} defaultValue="0000000000" required disabled={busy} /></label>
            <label>Demo OTP<input name="code" type="text" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} defaultValue="000000" required disabled={busy} /></label>
            <button className="btn" disabled={busy}>{busy ? 'Opening demo…' : 'Enter demo'}</button>
          </form>
          <button className="alternative" disabled={busy} onClick={() => { setShowDemo(false); setMessage(''); }}>Back to sign in</button>
        </> : phoneEnabled === null ? <p role="status">Loading sign-in options…</p> : phoneEnabled && !useEmail ? <>
          <h2 >{challenge ? 'Enter your code' : 'Sign in with your phone'}</h2>
          <p className="note">{challenge ? `Enter the six-digit code sent to +91 ${phone}.` : 'We’ll send a one-time code to your Indian mobile number.'}</p>
          <form className="grid gap-5" onSubmit={submitPhone}>
            {challenge ? (
              <label>Verification code<input className="otp" autoFocus name="code" key={challenge} type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required disabled={busy} /></label>
            ) : (
              <div className="grid grid-cols-[auto_1fr] items-end gap-3">
                <span className="rounded-md border border-[#77776b] bg-[#22221c] p-3" aria-label="India country code">+91</span>
                <label>Phone number<input placeholder="10-digit mobile" name="number" type="tel" inputMode="numeric" autoComplete="tel-national" pattern={demoEnabled ? '([6-9][0-9]{9}|0000000000)' : '[6-9][0-9]{9}'} required maxLength={10} value={phone} onChange={(event) => { setPhone(event.target.value); setRetryAt(0); setSeconds(0); }} disabled={busy} /></label>
              </div>
            )}
            <button className="btn" disabled={busy || (!challenge && seconds > 0)}>
              {busy ? (challenge ? 'Verifying…' : 'Sending…') : challenge ? 'Verify code' : seconds ? `Send available in ${seconds}s` : isDemoNumber ? 'Continue to demo' : 'Send SMS code'}
            </button>
            {challenge && <div className="flex flex-wrap gap-5 text-sm">
              <button type="button" className="underline disabled:opacity-60" disabled={busy || seconds > 0} onClick={sendCode}>{seconds > 0 ? `Resend in ${seconds}s` : 'Resend code'}</button>
              <button type="button" className="underline" disabled={busy} onClick={() => { setChallenge(null); setMessage(''); }}>Change number</button>
            </div>}
          </form>
          <button className="alternative" disabled={busy} onClick={() => { setUseEmail(true); setMessage(''); }}><Mail/>Use email instead</button>
        </> : <>
          <h2 >{register ? 'Create an account' : 'Welcome back'}</h2>
          <form onSubmit={submit} className="grid gap-5">
            {register && <label>Name<input name="name" autoComplete="name" required maxLength={100} /></label>}
            <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
            <div className="password"><label>Password<input aria-describedby={register?"hint":undefined} name="password" type={visible ? 'text' : 'password'} autoComplete={register ? 'new-password' : 'current-password'} required minLength={register ? 12 : undefined} maxLength={128} /></label>
            <button type="button" className="icon" aria-label={visible?"Hide password":"Show password"} onClick={() => setVisible(!visible)}>{visible?<EyeOff/>:<Eye/>}</button></div>{register&&<span id="hint" className="note">Use at least 12 characters.</span>}
            <button className="btn" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
          </form>
          <button className="alternative" disabled={busy} onClick={() => {
            setVisible(false); setRegister(!register);
            setMessage('');
          }}>{register ? 'Back to sign in' : 'Create an account'}</button>
          {phoneEnabled && <button className="alternative" disabled={busy} onClick={() => { setVisible(false); setUseEmail(false); setMessage(''); }}><Smartphone/>Use phone instead</button>}
        </>}
        {!user && !token && !showDemo && demoEnabled && <button className="alternative" disabled={busy} onClick={() => { setShowDemo(true); setMessage(''); }}><Ticket/> Try demo</button>}
        {message && <p className="mt-5 text-[#ffb9a7]" role="alert">{message}</p>}
        </div>
      </section>
    </main>
  );
}

export default function App() {
  return <BrowserRouter><AuthPage /></BrowserRouter>;
}
