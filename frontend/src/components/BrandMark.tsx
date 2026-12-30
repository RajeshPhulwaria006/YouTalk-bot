interface BrandMarkProps {
  size?: number;
}

export function BrandMark({ size = 28 }: BrandMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      aria-hidden="true"
      className="brand-mark"
    >
      <defs>
        <linearGradient id="yt-orange" x1="6" y1="6" x2="26" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#ff9a3c" />
          <stop offset="100%" stopColor="#f97316" />
        </linearGradient>
        <linearGradient id="yt-green" x1="22" y1="20" x2="42" y2="42" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#4ade80" />
          <stop offset="100%" stopColor="#16a34a" />
        </linearGradient>
      </defs>
      <path
        d="M24 4L28.5 18.5L43 22L28.5 25.5L24 24L18.5 25.5L5 22L19.5 18.5L24 4Z"
        fill="url(#yt-orange)"
      />
      <path
        d="M24 24L29.5 22.5L43 26L28.5 29.5L24 44L19.5 29.5L13 28L24 24Z"
        fill="url(#yt-green)"
      />
    </svg>
  );
}
