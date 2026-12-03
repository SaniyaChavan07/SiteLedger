import { NavLink } from 'react-router-dom';
import type { ReactNode } from 'react';
import './Sidebar.css';

interface NavItem {
  label: string;
  to: string;
  icon: ReactNode;
}

interface SidebarProps {
  navItems: NavItem[];
  open: boolean;
  onClose: () => void;
}

/** Left navigation column. Receives nav items from role-specific layouts. */
export function Sidebar({ navItems, open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <div
          className='sidebar-backdrop'
          onClick={onClose}
          aria-hidden='true'
        />
      )}

      <aside className={['sidebar', open ? 'sidebar--open' : ''].filter(Boolean).join(' ')}>
        <div className='sidebar__logo'>
          <span className='sidebar__logo-icon'>SL</span>
          <span className='sidebar__logo-text'>SiteLedger</span>
        </div>

        <nav className='sidebar__nav' aria-label='Main navigation'>
          <ul>
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to.endsWith('/admin') || item.to.endsWith('/operator')}
                  className={({ isActive }) =>
                    ['sidebar__link', isActive ? 'sidebar__link--active' : '']
                      .filter(Boolean)
                      .join(' ')
                  }
                  onClick={onClose}
                >
                  <span className='sidebar__icon' aria-hidden='true'>
                    {item.icon}
                  </span>
                  <span className='sidebar__label'>{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className='sidebar__footer'>
          <span className='sidebar__footer-text'>v1.0 SiteLedger</span>
        </div>
      </aside>
    </>
  );
}
