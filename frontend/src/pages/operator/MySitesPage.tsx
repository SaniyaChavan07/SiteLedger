/**
 * MySitesPage — Operator view of their currently assigned active sites.
 *
 * Uses GET /api/v1/sites which the backend already filters to only the
 * authenticated operator's active assignments. No additional endpoint needed.
 *
 * The operator sees only sites where:
 *   - They have an active (is_active=true) SiteAssignment
 *   - The site itself is active (is_active=true)
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, ErrorBanner, PageHeader, Spinner } from '../../components';
import { useSites } from '../../hooks/useSites';
import type { SiteOut } from '../../types/models';
import { formatINR, siteTypeName } from '../../types/models';
import './MySitesPage.css';
import '../ManagementPage.css';

export function MySitesPage() {
  const { data: sites, loading, error, reload } = useSites();
  const [search, setSearch] = useState('');
  const navigate = useNavigate();

  const filtered = (sites ?? []).filter((s) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      s.name.toLowerCase().includes(q) ||
      s.site_code.toLowerCase().includes(q) ||
      (s.address ?? '').toLowerCase().includes(q)
    );
  });

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='My Sites'
        subtitle='Sites currently assigned to you'
        actions={
          <button
            className='btn btn--secondary btn--sm'
            onClick={reload}
            aria-label='Refresh sites'
          >
            ↻ Refresh
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={reload} />}

      {/* Search bar */}
      <div className='my-sites__search-row'>
        <input
          className='form-input my-sites__search'
          type='search'
          placeholder='Search by site name, code or address…'
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label='Search sites'
        />
        {search && (
          <button
            className='btn btn--ghost btn--sm'
            onClick={() => setSearch('')}
            type='button'
          >
            Clear
          </button>
        )}
      </div>

      {/* Loading */}
      {loading && (
        <div className='my-sites__loading'>
          <Spinner size={36} />
        </div>
      )}

      {/* Empty state — no sites at all */}
      {!loading && !error && (sites ?? []).length === 0 && (
        <div className='my-sites__empty'>
          <p className='my-sites__empty-title'>No sites assigned</p>
          <p className='my-sites__empty-hint'>
            You have no active site assignments. Contact your administrator.
          </p>
        </div>
      )}

      {/* Empty state — search yielded nothing */}
      {!loading && !error && (sites ?? []).length > 0 && filtered.length === 0 && (
        <div className='my-sites__empty'>
          <p className='my-sites__empty-title'>No results</p>
          <p className='my-sites__empty-hint'>No sites match "{search}".</p>
        </div>
      )}

      {/* Site cards grid */}
      {!loading && filtered.length > 0 && (
        <div className='my-sites__grid'>
          {filtered.map((site) => (
            <SiteCard
              key={site.id}
              site={site}
              onView={() => navigate('/operator/sites/' + site.id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ── Site card ─────────────────────────────────────────────────────────────────

interface SiteCardProps {
  site: SiteOut;
  onView: () => void;
}

function SiteCard({ site, onView }: SiteCardProps) {
  return (
    <div className='site-card' role='article'>
      {/* Header */}
      <div className='site-card__header'>
        <div>
          <code className='site-card__code'>{site.site_code}</code>
          <h3 className='site-card__name'>{site.name}</h3>
        </div>
        <span className='badge badge--active'>Active</span>
      </div>

      {/* Meta */}
      <div className='site-card__meta'>
        <div className='site-card__meta-row'>
          <span className='site-card__meta-label'>Type</span>
          <span className='site-card__meta-value'>{siteTypeName(site.site_type_id)}</span>
        </div>
        {site.address && (
          <div className='site-card__meta-row'>
            <span className='site-card__meta-label'>Address</span>
            <span className='site-card__meta-value'>{site.address}</span>
          </div>
        )}
        <div className='site-card__meta-row'>
          <span className='site-card__meta-label'>Budget</span>
          <span className='site-card__meta-value site-card__budget'>
            {formatINR(site.budget)}
          </span>
        </div>
      </div>

      {/* Action */}
      <div className='site-card__footer'>
        <Button size='sm' onClick={onView}>
          View Details →
        </Button>
      </div>
    </div>
  );
}
