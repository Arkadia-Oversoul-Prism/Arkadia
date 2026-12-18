/**
 * The Arkadia mark: a geometric "A" cut from a single ascending stroke, with a
 * small gold node at the apex. It reads at 20px, works as a favicon, and is
 * drawn from `currentColor` so it inherits the surrounding tone.
 */
import type { SVGProps } from "react";

export function BrandGlyph({
  size = 20,
  ...rest
}: { size?: number } & SVGProps<SVGSVGElement>) {
  return (
    <svg
      className="brand-glyph"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      <path
        d="M4.5 19.5 12 4.5l7.5 15"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M8.2 14.2h7.6" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      <circle cx="12" cy="4.5" r="1.7" fill="var(--gold, #d8bb7c)" />
    </svg>
  );
}

export function BrandMark({
  size = 20,
  showWordmark = true,
  className,
}: {
  size?: number;
  showWordmark?: boolean;
  className?: string;
}) {
  return (
    <span className={`brand-mark${className ? ` ${className}` : ""}`}>
      <BrandGlyph size={size} />
      {showWordmark ? <span className="brand-wordmark">Arkadia</span> : null}
    </span>
  );
}
