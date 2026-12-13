import { Component, useLayoutEffect, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';
export function Brand() {
  return (
    <span className="brand">
      <img src="/logo.png" alt="" />
      scene.
    </span>
  );
}
export function Art({ name, size = 120 }: { name: string; size?: number }) {
  return (
    <img
      className="art"
      src={`/assets/${name}.webp`}
      alt=""
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      style={{ aspectRatio: '1', objectFit: 'contain' }}
    />
  );
}

export function Dialog({
  title,
  close,
  children,
  busy = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const element = ref.current!;
    element.showModal();
    return () => element.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className="row justify-between mb-5">
        <h3>{title}</h3>
        <button className="icon" aria-label="Close" disabled={busy} onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Empty({ art, text, children }: { art: string; text: string; children?: ReactNode }) {
  return (
    <div className="stack justify-items-center text-center py-8">
      <Art name={art} size={155} />
      <h3>{text}</h3>
      {children}
    </div>
  );
}
export function Failure({ error, retry }: { error: string; retry: () => void }) {
  return (
    <div role="alert" className="stack justify-items-center py-6">
      <Art name="notification-bell" />
      <p>{error}</p>
      <button className="outlineBtn" onClick={retry}>
        Retry
      </button>
    </div>
  );
}
export class Boundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <Failure error="This page could not be displayed." retry={() => location.reload()} />
    ) : (
      this.props.children
    );
  }
}
