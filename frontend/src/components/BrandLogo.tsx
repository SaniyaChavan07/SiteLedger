import { useState } from 'react';
import { BRAND } from '../brand';

type Size = 'sm' | 'md' | 'lg';

const SIZE_PX: Record<Size, number> = {
  sm: 32,
  md: 48,
  lg: 64,
};

interface BrandLogoProps {
  size?: Size;
  showText?: boolean;
}

function GaneshaIcon({ height }: { height: number }) {
  return (
    <svg
      viewBox="0 0 120 180"
      height={height}
      width={(height * 120) / 180}
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Ganesha motif"
    >
      {/* Crown gem (oval) */}
      <ellipse cx="60" cy="12" rx="8" ry="6" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />

      {/* Crown wavy lines (tilak ornament) — three horizontal arcs below the gem */}
      <path d="M42 26 Q60 21 78 26" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <path d="M40 34 Q60 29 80 34" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <path d="M38 42 Q60 37 82 42" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />

      {/* Head — large oval */}
      <ellipse cx="60" cy="78" rx="38" ry="40" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />

      {/* Left ear — large fan arc */}
      <path d="M22 60 Q-8 78 20 110" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <path d="M22 60 Q5 85 20 110" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />

      {/* Right ear — large fan arc */}
      <path d="M98 60 Q128 78 100 110" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <path d="M98 60 Q115 85 100 110" stroke="#C9A84C" strokeWidth="2.5" fill="none" strokeLinecap="round" />

      {/* Eyes */}
      <circle cx="47" cy="72" r="3.5" stroke="#C9A84C" strokeWidth="2" fill="none" />
      <circle cx="73" cy="72" r="3.5" stroke="#C9A84C" strokeWidth="2" fill="none" />

      {/* Trunk — curling down and left */}
      <path
        d="M60 100 Q52 118 44 128 Q36 138 42 148 Q48 156 54 150"
        stroke="#C9A84C"
        strokeWidth="2.5"
        fill="none"
        strokeLinecap="round"
      />

      {/* Body — teardrop shape */}
      <path
        d="M28 118 Q22 155 60 170 Q98 155 92 118"
        stroke="#C9A84C"
        strokeWidth="2.5"
        fill="none"
        strokeLinecap="round"
      />

      {/* Belly mark (teardrop / navel dot) */}
      <ellipse cx="60" cy="148" rx="7" ry="9" stroke="#C9A84C" strokeWidth="2" fill="none" />
    </svg>
  );
}

export function BrandLogo({ size = 'md', showText = true }: BrandLogoProps) {
  const [imgError, setImgError] = useState(false);
  const height = SIZE_PX[size];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
      {imgError ? (
        <GaneshaIcon height={height} />
      ) : (
        <img
          src={BRAND.logoSrc}
          alt={BRAND.name}
          height={height}
          onError={() => setImgError(true)}
          style={{ objectFit: 'contain' }}
        />
      )}
      {showText && (
        <span
          style={{
            fontWeight: 600,
            fontSize: size === 'sm' ? 11 : size === 'md' ? 13 : 16,
            color: '#C9A84C',
            letterSpacing: '0.03em',
            textAlign: 'center',
          }}
        >
          {BRAND.name}
        </span>
      )}
    </div>
  );
}
