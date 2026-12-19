import { useState, useRef, useEffect } from 'react';
import { useAuth } from '../auth';
import { useLanguage } from '../i18n/LanguageContext';
import './Topbar.css';

interface TopbarProps {
  pageTitle: string;
  onMenuToggle: () => void;
}

/** Top bar: hamburger (mobile), page title, user menu with initials + logout. */
export function Topbar({ pageTitle, onMenuToggle }: TopbarProps) {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // close dropdown when clicking outside
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  const { lang, toggle: toggleLang, t } = useLanguage();
  const initials = getInitials(user?.full_name, user?.email);
  const displayName = user?.full_name ?? user?.email ?? '';
  const roleLabel = 'Admin';

  return (
    <header className='topbar'>
      <button
        className='topbar__hamburger'
        aria-label='Toggle navigation menu'
        onClick={onMenuToggle}
      >
        <HamburgerIcon />
      </button>

      <h2 className='topbar__title'>{pageTitle}</h2>

      <div className='topbar__right'>
        <button
          className='topbar__lang-toggle'
          onClick={toggleLang}
          title={lang === 'en' ? 'Switch to Marathi' : 'Switch to English'}
          aria-label='Toggle language'
        >
          <span className={`lang-option ${lang === 'en' ? 'lang-option--active' : ''}`}>EN</span>
          <span className='lang-divider'>|</span>
          <span className={`lang-option ${lang === 'mr' ? 'lang-option--active' : ''}`}>म</span>
        </button>
        <div className='topbar__user-menu' ref={menuRef}>
          <button
            className='topbar__avatar'
            aria-label='User menu'
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
          >
            <span>{initials}</span>
          </button>

          {menuOpen && (
            <div className='topbar__dropdown' role='menu'>
              <div className='topbar__dropdown-info'>
                <p className='topbar__dropdown-name'>{displayName}</p>
                <p className='topbar__dropdown-email'>{user?.email}</p>
                <span className='topbar__dropdown-role'>{roleLabel}</span>
              </div>
              <div className='topbar__dropdown-divider' />
              <button
                className='topbar__dropdown-logout'
                role='menuitem'
                onClick={() => { setMenuOpen(false); logout(); }}
              >
                <LogoutIcon />
                {t.signOut}
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function getInitials(fullName?: string, email?: string): string {
  if (fullName && fullName.trim()) {
    return fullName
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w[0])
      .join('')
      .toUpperCase();
  }
  if (email) return email[0].toUpperCase();
  return 'U';
}

function HamburgerIcon() {
  return (
    <svg width='20' height='20' viewBox='0 0 20 20' fill='currentColor' aria-hidden='true'>
      <rect y='3' width='20' height='2' rx='1' />
      <rect y='9' width='20' height='2' rx='1' />
      <rect y='15' width='20' height='2' rx='1' />
    </svg>
  );
}

function LogoutIcon() {
  return (
    <svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' strokeWidth='2' strokeLinecap='round' strokeLinejoin='round' aria-hidden='true'>
      <path d='M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4' />
      <polyline points='16 17 21 12 16 7' />
      <line x1='21' y1='12' x2='9' y2='12' />
    </svg>
  );
}
