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

import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, ErrorBanner, PageHeader, Pagination, Spinner, TableFilters } from '../../components';
import { listSitesPage } from '../../api/siteApi';
import { useFetch } from '../../hooks/useFetch';
import type { SiteOut } from '../../types/models';
import { formatINR, siteTypeName } from '../../types/models';
import './MySitesPage.css';
import '../ManagementPage.css';

export function MySitesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const fetcher = useCallback(() => listSitesPage({
    page,
    page_size: pageSize,
    search: search || undefined,
  }), [page, pageSize, search]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search]);
  const sites = data?.items ?? [];
  const navigate = useNavigate();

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
      <TableFilters
        search={search}
        searchPlaceholder='Search sites'
        onSearchChange={(value) => { setSearch(value); setPage(1); }}
        onClear={() => { setSearch(''); setPage(1); }}
      />

      {/* Loading */}
      {loading && (
        <div className='my-sites__loading'>
          <Spinner size={36} />
        </div>
      )}

      {/* Empty state — no sites at all */}
      {!loading && !error && sites.length === 0 && (
        <div className='my-sites__empty'>
          <p className='my-sites__empty-title'>No sites assigned</p>
          <p className='my-sites__empty-hint'>
            You have no active site assignments. Contact your administrator.
          </p>
        </div>
      )}

      {/* Empty state — search yielded nothing */}
      {!loading && !error && data && data.total > 0 && sites.length === 0 && (
        <div className='my-sites__empty'>
          <p className='my-sites__empty-title'>No results</p>
          <p className='my-sites__empty-hint'>No sites match "{search}".</p>
        </div>
      )}

      {/* Site cards grid */}
      {!loading && sites.length > 0 && (
        <div className='my-sites__grid'>
          {sites.map((site) => (
            <SiteCard
              key={site.id}
              site={site}
              onView={() => navigate('/operator/sites/' + site.id)}
            />
          ))}
        </div>
      )}
      {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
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
