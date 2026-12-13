import { Brand, Art } from './Ui';
import { Eye, EyeOff, Mail, Smartphone, Ticket } from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { BrowserRouter, useNavigate } from 'react-router-dom';
import { Shell } from './Shell';
import { ApiError, authRequest, type User } from './auth';

const sessionKey = 'scene.session';
function AuthPage() {
  const navigate = useNavigate();
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey));
  const [user, setUser] = useState<User | null>(null);
  const [staff, adminMode] = useState(false);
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
    authRequest<{ enabled: boolean }>('phone/status')
      .then(({ enabled }) => {
        if (active) setPhoneEnabled(enabled);
      })
      .catch(() => {
        if (active) setPhoneEnabled(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    authRequest<{ enabled: boolean }>('demo/status')
      .then(({ enabled }) => {
        if (active) setDemoEnabled(enabled);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  async function submitDemo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setMessage('');
    setBusy(true);
    try {
      const session = await authRequest<{ access_token: string }>('demo', {
        phone: form.get('phone'),
        code: form.get('code'),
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
      const result = await authRequest<{ challenge_id: string; resend_after: number }>('phone/send', {
        phone: '+91' + phone,
      });
      if (
        !result.challenge_id ||
        typeof result.challenge_id !== 'string' ||
        !Number.isInteger(result.resend_after) ||
        result.resend_after < 0
      )
        throw new Error();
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
        adminMode(false);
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
        challenge_id: challenge,
        code,
      });
      sessionStorage.setItem(sessionKey, session.access_token);
      setToken(session.access_token);
      setChallenge(null);
      setPhone('');
    } catch (error) {
      setMessage(
        error instanceof ApiError && error.status === 401
          ? 'Incorrect, expired or exhausted code. Check the digits or request a new code when available.'
          : error instanceof ApiError
            ? error.message
            : 'Could not verify the code. Try again.',
      );
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!token) return;
    let active = true;
    authRequest<User>('me', undefined, token)
      .then((profile) => {
        if (!active) return;
        setUser(profile);
      })
      .catch((error: unknown) => {
        if (!active) return;
        sessionStorage.removeItem(sessionKey);
        setToken(null);
        setUser(null);
        setMessage(
          error instanceof ApiError && error.status === 401
            ? 'Your session expired. Sign in again.'
            : 'Could not restore your session.',
        );
      });
    return () => {
      active = false;
    };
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
      if (staff) {
        const profile = await authRequest<User>('me', undefined, session.access_token);
        if (profile.role !== 'admin') {
          setMessage('Administrator access is required.');
          return;
        }
        navigate('/admin', { replace: true });
      }
      sessionStorage.setItem(sessionKey, session.access_token);
      setToken(session.access_token);
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : 'Could not connect. Try again.');
    } finally {
      setBusy(false);
    }
  }

  if (user && token)
    return (
      <Shell
        user={user}
        token={token}
        onUnauthorized={expireSession}
        logout={() => {
          adminMode(false);
          sessionStorage.removeItem(sessionKey);
          setToken(null);
          setUser(null);
          setMessage('');
          setVisible(false);
          setRegister(false);
        }}
      />
    );

  if (token) {
    return (
      <main className="grid min-h-dvh place-items-center px-6">
        <div className="grid justify-items-center gap-4 text-center">
          <Brand />
          <p className="note" role="status">Restoring your session…</p>
        </div>
      </main>
    );
  }

  return (
    <main className="welcome">
      <header>
        <h1>
          <Brand />
        </h1>
        <div className="billboard">
          <p className="display">
            Your city.
            <br />
            Your people.
            <br />
            <em>Your scene.</em>
          </p>
          <Art
            size={580}
            name={
              showDemo
                ? 'popcorn-ticket'
                : challenge
                  ? 'retro-phone-verification'
                  : register
                    ? 'happy-popcorn'
                    : 'retro-performer-ticket'
            }
          />
        </div>
      </header>
      <section>
        <div className="stack">
          <p className="kicker">
            {showDemo
              ? 'Reviewer access'
              : challenge
                ? 'Mobile verification'
                : register && (useEmail || !phoneEnabled)
                  ? 'Join Scene'
                  : 'Welcome to Scene'}
          </p>
          {showDemo ? (
            <>
              <h2>Try Scene</h2>
              <p className="note">
                Explore with a fresh demo account. No personal details or SMS required. Default limits
                are 4 tickets per booking and 8 active per account. Shared event limits apply.
                Reservations normally expire after 30 minutes.
              </p>
              <p className="text-sm">
                Demo phone: 0000000000
                <br />
                OTP: 000000
              </p>
              <form className="grid gap-5" onSubmit={submitDemo}>
                <label>
                  Demo phone
                  <input
                    name="phone"
                    type="tel"
                    inputMode="numeric"
                    pattern="[0-9]{10}"
                    maxLength={10}
                    defaultValue="0000000000"
                    required
                    disabled={busy}
                  />
                </label>
                <label>
                  Demo OTP
                  <input
                    name="code"
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]{6}"
                    maxLength={6}
                    defaultValue="000000"
                    required
                    disabled={busy}
                  />
                </label>
                <button className="btn" disabled={busy}>
                  {busy ? 'Opening demo…' : 'Enter demo'}
                </button>
              </form>
              <button
                className="alternative"
                disabled={busy}
                onClick={() => {
                  setShowDemo(false);
                  setMessage('');
                }}
              >
                Back to sign in
              </button>
            </>
          ) : phoneEnabled === null ? (
            <p role="status">Loading sign-in options…</p>
          ) : phoneEnabled && !useEmail ? (
            <>
              <h2>{challenge ? 'Enter your code' : 'Sign in with your phone'}</h2>
              <p className="note">
                {challenge
                  ? `Enter the six-digit code sent to +91 ${phone}.`
                  : 'We’ll send a one-time code to your Indian mobile number.'}
              </p>
              <form className="grid gap-5" onSubmit={submitPhone}>
                {challenge ? (
                  <label>
                    Verification code
                    <input
                      className="otp"
                      autoFocus
                      name="code"
                      key={challenge}
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      pattern="[0-9]{6}"
                      maxLength={6}
                      required
                      disabled={busy}
                    />
                  </label>
                ) : (
                  <div className="grid grid-cols-[auto_1fr] items-end gap-3">
                    <span
                      className="rounded-md border border-[#77776b] bg-[#22221c] p-3"
                      aria-label="India country code"
                    >
                      +91
                    </span>
                    <label>
                      Phone number
                      <input
                        placeholder="10-digit mobile"
                        name="number"
                        type="tel"
                        inputMode="numeric"
                        autoComplete="tel-national"
                        pattern={demoEnabled ? '([6-9][0-9]{9}|0000000000)' : '[6-9][0-9]{9}'}
                        required
                        maxLength={10}
                        value={phone}
                        onChange={(event) => {
                          setPhone(event.target.value);
                          setRetryAt(0);
                          setSeconds(0);
                        }}
                        disabled={busy}
                      />
                    </label>
                  </div>
                )}
                <button className="btn" disabled={busy || (!challenge && seconds > 0)}>
                  {busy
                    ? challenge
                      ? 'Verifying…'
                      : 'Sending…'
                    : challenge
                      ? 'Verify code'
                      : seconds
                        ? `Send available in ${seconds}s`
                        : isDemoNumber
                          ? 'Continue to demo'
                          : 'Send SMS code'}
                </button>
                {challenge && (
                  <div className="flex flex-wrap gap-5 text-sm">
                    <button
                      type="button"
                      className="underline disabled:opacity-60"
                      disabled={busy || seconds > 0}
                      onClick={sendCode}
                    >
                      {seconds > 0 ? `Resend in ${seconds}s` : 'Resend code'}
                    </button>
                    <button
                      type="button"
                      className="underline"
                      disabled={busy}
                      onClick={() => {
                        setChallenge(null);
                        setMessage('');
                      }}
                    >
                      Change number
                    </button>
                  </div>
                )}
              </form>
              <button
                className="alternative"
                disabled={busy}
                onClick={() => {
                  setUseEmail(true);
                  setMessage('');
                }}
              >
                <Mail />
                Use email instead
              </button>
            </>
          ) : (
            <>
              <h2>{staff ? 'Administrator access' : register ? 'Create an account' : 'Welcome back'}</h2>
              <form onSubmit={submit} className="grid gap-5">
                {register && (
                  <label>
                    Name
                    <input name="name" autoComplete="name" required maxLength={100} />
                  </label>
                )}
                <label>
                  Email
                  <input name="email" type="email" autoComplete="email" required maxLength={254} />
                </label>
                <div className="password">
                  <label>
                    Password
                    <input
                      aria-describedby={register ? 'hint' : undefined}
                      name="password"
                      type={visible ? 'text' : 'password'}
                      autoComplete={register ? 'new-password' : 'current-password'}
                      required
                      minLength={register ? 12 : undefined}
                      maxLength={128}
                    />
                  </label>
                  <button
                    type="button"
                    className="icon"
                    aria-label={visible ? 'Hide password' : 'Show password'}
                    onClick={() => setVisible(!visible)}
                  >
                    {visible ? <EyeOff /> : <Eye />}
                  </button>
                </div>
                {register && (
                  <span id="hint" className="note">
                    Use at least 12 characters.
                  </span>
                )}
                <button className="btn" disabled={busy}>
                  {busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}
                </button>
              </form>
              <button
                className="alternative"
                disabled={busy}
                onClick={() => {
                  setVisible(false);
                  if (staff) {
                    adminMode(false);
                    return;
                  }
                  setRegister(!register);
                  setMessage('');
                }}
              >
                {staff ? 'Customer sign in' : register ? 'Back to sign in' : 'Create an account'}
              </button>
              {phoneEnabled && (
                <button
                  className="alternative"
                  disabled={busy}
                  onClick={() => {
                    setVisible(false);
                    adminMode(false);
                    setUseEmail(false);
                    setMessage('');
                  }}
                >
                  <Smartphone />
                  Use phone instead
                </button>
              )}
            </>
          )}
          {!showDemo && demoEnabled && (
            <button
              className="alternative"
              disabled={busy}
              onClick={() => {
                adminMode(false);
                setShowDemo(true);
                setMessage('');
              }}
            >
              <Ticket /> Try demo
            </button>
          )}
          {!staff && !showDemo && !challenge && (
            <button
              className="alternative"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setMessage('');
                try {
                  const session = await authRequest<{ access_token: string }>('admin-access', {});
                  sessionStorage.setItem(sessionKey, session.access_token);
                  navigate('/admin', { replace: true });
                  setToken(session.access_token);
                } catch (error) {
                  setMessage(error instanceof ApiError ? error.message : 'Could not open admin. Try again.');
                } finally {
                  setBusy(false);
                }
              }}
            >
              Admin sign in
            </button>
          )}
          {message && (
            <p className="mt-5 text-[#ffb9a7]" role="alert">
              {message}
            </p>
          )}
        </div>
      </section>
    </main>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthPage />
    </BrowserRouter>
  );
}
