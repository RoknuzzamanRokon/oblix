export function LogoMark({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 22 22" aria-hidden>
      <circle cx="11" cy="11" r="8.5" fill="none" stroke="var(--color-accent)" strokeWidth="2.4" />
      <circle cx="11" cy="11" r="2.6" fill="var(--color-accent)" />
    </svg>
  );
}
