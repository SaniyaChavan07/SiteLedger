import { BRAND } from '../brand';

type Size = 'sm' | 'md' | 'lg';
const SIZE_PX: Record<Size, number> = { sm: 72, md: 88, lg: 110 };

interface BrandLogoProps {
  size?: Size;
  showText?: boolean;
}

export function BrandLogo({ size = 'md', showText = true }: BrandLogoProps) {
  const px = SIZE_PX[size];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
      <img
        src='/brand-logo.png'
        alt='Ganesha logo'
        width={px}
        height={px}
        style={{ objectFit: 'contain', display: 'block' }}
      />
      {showText && (
        <span
          style={{
            fontWeight: 700,
            fontSize: size === 'sm' ? 13 : size === 'md' ? 14 : 17,
            background: 'linear-gradient(135deg, #f5d27a, #c8860a)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
            backgroundClip: 'text',
            letterSpacing: '0.04em',
            textAlign: 'center',
            lineHeight: 1.3,
          }}
        >
          {BRAND.name}
        </span>
      )}
    </div>
  );
}
