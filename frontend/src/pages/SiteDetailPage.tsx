import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  Card,
  ConfirmDialog,
  DataTable,
  ErrorBanner,
  FormField,
  Modal,
  PageHeader,
  Spinner,
  StatCard,
} from '../components';
import type { Column } from '../components';
import { getSite } from '../api/siteApi';
import { getBudget, createBudget, updateBudget } from '../api/budgetApi';
import { listAssignments, createAssignment, endAssignment } from '../api/assignmentApi';
import { listUsers } from '../api/userApi';
import { deactivateSite } from '../api/siteApi';
import type { AssignmentOut, BudgetOut, SiteOut, UserOut } from '../types/models';
import { formatDate, formatINR } from '../types/models';
import { SiteFormModal } from './SiteFormModal';
import './ManagementPage.css';

export function SiteDetailPage() {
  const { siteId } = useParams<{ siteId: string }>();
  const numericId = Number(siteId);
  const navigate = useNavigate();

  const [site, setSite] = useState<SiteOut | null>(null);
  const [budget, setBudget] = useState<BudgetOut | null | undefined>(undefined);
  const [assignments, setAssignments] = useState<AssignmentOut[]>([]);
  const [operators, setOperators] = useState<UserOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const loadRequestId = useRef(0);

  // Modal states
  const [editSiteOpen, setEditSiteOpen] = useState(false);
  const [deactivateOpen, setDeactivateOpen] = useState(false);
  const [deactivating, setDeactivating] = useState(false);
  const [budgetModalOpen, setBudgetModalOpen] = useState(false);
  const [budgetAmount, setBudgetAmount] = useState('');
  const [budgetNotes, setBudgetNotes] = useState('');
  const [budgetSubmitting, setBudgetSubmitting] = useState(false);
  const [budgetError, setBudgetError] = useState('');
  const [assignModalOpen, setAssignModalOpen] = useState(false);
  const [selectedOperatorId, setSelectedOperatorId] = useState('');
  const [assignSubmitting, setAssignSubmitting] = useState(false);
  const [assignError, setAssignError] = useState('');
  const [endConfirmAssign, setEndConfirmAssign] = useState<AssignmentOut | null>(null);
  const [endingAssign, setEndingAssign] = useState(false);

  const fetchSiteData = useCallback(
    () => Promise.all([
      getSite(numericId),
      getBudget(numericId),
      listAssignments(numericId),
      listUsers(),
    ]),
    [numericId]
  );

  const applySiteData = useCallback(
    ([siteData, budgetData, assignData, usersData]: Awaited<ReturnType<typeof fetchSiteData>>) => {
      setSite(siteData);
      setBudget(budgetData);
      setAssignments(assignData);
      setOperators(usersData.filter((u) => u.role === 'SITE_OPERATOR' && u.is_active));
      setError(null);
      setLoading(false);
    },
    []
  );

  const loadAll = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchSiteData();
      if (requestId === loadRequestId.current) applySiteData(data);
    } catch (err) {
      if (requestId === loadRequestId.current) {
        setError(err instanceof Error ? err.message : 'Failed to load site');
        setLoading(false);
      }
    }
  }, [applySiteData, fetchSiteData]);

  useEffect(() => {
    const requestId = ++loadRequestId.current;
    fetchSiteData()
      .then((data) => {
        if (requestId === loadRequestId.current) applySiteData(data);
      })
      .catch((err: unknown) => {
        if (requestId === loadRequestId.current) {
          setError(err instanceof Error ? err.message : 'Failed to load site');
          setLoading(false);
        }
      });
    return () => { loadRequestId.current += 1; };
  }, [applySiteData, fetchSiteData]);

  async function handleDeactivate() {
    setDeactivating(true);
    try {
      await deactivateSite(numericId);
      setDeactivateOpen(false);
      navigate('/admin/sites');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Deactivation failed');
      setDeactivateOpen(false);
    } finally {
      setDeactivating(false);
    }
  }

  async function handleBudgetSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!budgetAmount.trim()) { setBudgetError('Amount is required'); return; }
    const val = Number(budgetAmount);
    if (isNaN(val) || val < 0) { setBudgetError('Enter a valid non-negative amount'); return; }
    setBudgetSubmitting(true);
    setBudgetError('');
    try {
      if (budget === null) {
        await createBudget(numericId, { approved_amount: budgetAmount.trim(), notes: budgetNotes.trim() || undefined });
      } else {
        await updateBudget(numericId, { approved_amount: budgetAmount.trim(), notes: budgetNotes.trim() || undefined });
      }
      setBudgetModalOpen(false);
      await loadAll();
    } catch (err) {
      setBudgetError(err instanceof Error ? err.message : 'Failed to save budget');
    } finally {
      setBudgetSubmitting(false);
    }
  }

  function openBudgetModal() {
    setBudgetAmount(budget ? budget.approved_amount : '');
    setBudgetNotes(budget?.notes ?? '');
    setBudgetError('');
    setBudgetModalOpen(true);
  }

  async function handleAssignSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!selectedOperatorId) { setAssignError('Select an operator'); return; }
    setAssignSubmitting(true);
    setAssignError('');
    try {
      await createAssignment(numericId, { operator_id: Number(selectedOperatorId) });
      setAssignModalOpen(false);
      await loadAll();
    } catch (err) {
      setAssignError(err instanceof Error ? err.message : 'Failed to assign operator');
    } finally {
      setAssignSubmitting(false);
    }
  }

  async function handleEndAssignment() {
    if (!endConfirmAssign) return;
    setEndingAssign(true);
    try {
      await endAssignment(numericId, endConfirmAssign.id);
      setEndConfirmAssign(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to end assignment');
      setEndConfirmAssign(null);
    } finally {
      setEndingAssign(false);
    }
  }

  const assignmentColumns: Column<AssignmentOut>[] = [
    {
      key: 'operator',
      header: 'Operator',
      render: (r) => {
        const op = operators.find((u) => u.id === r.operator_id);
        return op ? op.full_name : 'User #' + r.operator_id;
      },
    },
    { key: 'assigned', header: 'Assigned At', render: (r) => formatDate(r.assigned_at) },
    { key: 'ended',    header: 'Ended At',    render: (r) => r.ended_at ? formatDate(r.ended_at) : '-' },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <span className={'badge ' + (r.is_active ? 'badge--active' : 'badge--inactive')}>
          {r.is_active ? 'Active' : 'Ended'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: '',
      render: (r) =>
        r.is_active ? (
          <Button variant='danger' size='sm' onClick={() => setEndConfirmAssign(r)}>
            End
          </Button>
        ) : null,
    },
  ];

  if (loading && !site) {
    return <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}><Spinner size={40} /></div>;
  }

  if (error && !site) {
    return <ErrorBanner message={error} onRetry={loadAll} />;
  }

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={site?.name ?? 'Site'}
        subtitle={(site?.site_code ?? '') + (site ? ' - ' + (site.is_active ? 'Active' : 'Inactive') : '')}
        actions={
          <>
            <Button variant='secondary' onClick={() => setEditSiteOpen(true)}>Edit</Button>
            <Button
              variant='danger'
              onClick={() => setDeactivateOpen(true)}
              disabled={!site?.is_active}
            >
              Deactivate
            </Button>
          </>
        }
      />

      {error && <ErrorBanner message={error} />}

      {/* Stats row */}
      {site && (
        <div className='mgmt-stats'>
          <StatCard label='Budget' value={formatINR(site.budget)} />
        </div>
      )}

      {/* Budget card */}
      <Card>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>Budget</h3>
          <Button variant='secondary' size='sm' onClick={openBudgetModal}>
            {budget === null ? 'Add Budget' : 'Edit Budget'}
          </Button>
        </div>
        <div style={{ padding: 'var(--space-5) var(--space-6)' }}>
          {budget === undefined && <Spinner size={20} />}
          {budget === null && <p style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>No budget set for this site.</p>}
          {budget && (
            <div>
              <p style={{ fontSize: 'var(--text-2xl)', fontWeight: 'var(--fw-bold)' }}>{formatINR(budget.approved_amount)}</p>
              {budget.notes && <p style={{ marginTop: 'var(--space-2)', fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>{budget.notes}</p>}
            </div>
          )}
        </div>
      </Card>

      {/* Assignments */}
      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>Operator Assignments</h3>
          <Button size='sm' onClick={() => { setAssignError(''); setSelectedOperatorId(''); setAssignModalOpen(true); }}>
            Assign Operator
          </Button>
        </div>
        <DataTable
          columns={assignmentColumns}
          rows={assignments}
          rowKey={(r) => r.id}
          emptyMessage='No assignments for this site.'
        />
      </div>

      {/* Edit site modal */}
      {editSiteOpen && site && (
        <SiteFormModal
          mode='edit'
          site={site}
          onClose={() => setEditSiteOpen(false)}
          onSuccess={async () => { setEditSiteOpen(false); await loadAll(); }}
        />
      )}

      {/* Deactivate confirm */}
      <ConfirmDialog
        open={deactivateOpen}
        onClose={() => setDeactivateOpen(false)}
        onConfirm={handleDeactivate}
        title='Deactivate Site'
        message={'Are you sure you want to deactivate ' + (site?.name ?? 'this site') + '? This cannot be undone from the UI.'}
        confirmLabel='Deactivate'
        confirmVariant='danger'
        loading={deactivating}
      />

      {/* Budget modal */}
      <Modal
        open={budgetModalOpen}
        onClose={() => setBudgetModalOpen(false)}
        title={budget === null ? 'Add Budget' : 'Edit Budget'}
        width='400px'
        footer={
          <>
            <Button variant='ghost' onClick={() => setBudgetModalOpen(false)} disabled={budgetSubmitting}>Cancel</Button>
            <Button variant='primary' onClick={handleBudgetSubmit as unknown as React.MouseEventHandler} disabled={budgetSubmitting}>
              {budgetSubmitting ? <><Spinner size={14} /> Saving...</> : 'Save'}
            </Button>
          </>
        }
      >
        <form onSubmit={handleBudgetSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
          {budgetError && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{budgetError}</p>}
          <FormField id='bd-amount' label='Approved Amount (INR)' required>
            <input
              className='form-input'
              type='number'
              min='0'
              step='0.01'
              value={budgetAmount}
              onChange={(e) => setBudgetAmount(e.target.value)}
            />
          </FormField>
          <FormField id='bd-notes' label='Notes'>
            <input className='form-input' value={budgetNotes} onChange={(e) => setBudgetNotes(e.target.value)} />
          </FormField>
        </form>
      </Modal>

      {/* Assign operator modal */}
      <Modal
        open={assignModalOpen}
        onClose={() => setAssignModalOpen(false)}
        title='Assign Operator'
        width='400px'
        footer={
          <>
            <Button variant='ghost' onClick={() => setAssignModalOpen(false)} disabled={assignSubmitting}>Cancel</Button>
            <Button variant='primary' onClick={handleAssignSubmit as unknown as React.MouseEventHandler} disabled={assignSubmitting}>
              {assignSubmitting ? <><Spinner size={14} /> Assigning...</> : 'Assign'}
            </Button>
          </>
        }
      >
        <form onSubmit={handleAssignSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
          {assignError && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{assignError}</p>}
          <FormField id='asgn-op' label='Select Operator' required>
            <select
              className='form-select'
              value={selectedOperatorId}
              onChange={(e) => setSelectedOperatorId(e.target.value)}
            >
              <option value=''>Choose an operator...</option>
              {operators.map((op) => (
                <option key={op.id} value={String(op.id)}>{op.full_name} ({op.email})</option>
              ))}
            </select>
          </FormField>
        </form>
      </Modal>

      {/* End assignment confirm */}
      <ConfirmDialog
        open={endConfirmAssign !== null}
        onClose={() => setEndConfirmAssign(null)}
        onConfirm={handleEndAssignment}
        title='End Assignment'
        message='Are you sure you want to end this operator assignment?'
        confirmLabel='End Assignment'
        confirmVariant='danger'
        loading={endingAssign}
      />
    </div>
  );
}
