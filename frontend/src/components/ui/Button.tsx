import type { ButtonHTMLAttributes } from 'react';

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary'; busy?: boolean };
export default function Button({ variant = 'primary', busy, disabled, className = '', type = 'button', ...props }: Props) {
  return <button {...props} type={type} className={`button ${variant} ${className}`} disabled={disabled || busy} aria-busy={busy || undefined} />;
}
