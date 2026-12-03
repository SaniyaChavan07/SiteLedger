import { useState } from "react";
import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import "./AppLayout.css";

interface NavItem {
  label: string;
  to: string;
  icon: ReactNode;
}

interface AppLayoutProps {
  navItems: NavItem[];
  children: ReactNode;
}

/** Shared shell: sidebar + topbar + scrollable page content.
 *  AdminLayout and OperatorLayout both use this, passing role-specific nav. */
export function AppLayout({ navItems, children }: AppLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();

  // Derive a readable page title from the last path segment
  const segment = location.pathname.split("/").filter(Boolean).pop() ?? "dashboard";
  const pageTitle = segment.charAt(0).toUpperCase() + segment.slice(1).replace(/-/g, " ");

  return (
    <div className="app-layout">
      <Sidebar
        navItems={navItems}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="app-layout__body">
        <Topbar
          pageTitle={pageTitle}
          onMenuToggle={() => setSidebarOpen((prev) => !prev)}
        />

        <main className="app-layout__main">
          {children}
        </main>
      </div>
    </div>
  );
}
