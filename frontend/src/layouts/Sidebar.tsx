import { NavLink } from 'react-router-dom';
import type { ReactNode } from 'react';
import { BrandLogo } from '../components';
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
        <div className='sidebar__brand'>
          <BrandLogo size="sm" showText={true} />
        </div>

        <nav className='sidebar__nav' aria-label='Main navigation'>
          <ul>
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to.endsWith('/admin')}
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
      </aside>
    </>
  );
}
