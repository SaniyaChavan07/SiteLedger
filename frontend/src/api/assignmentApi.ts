import { apiFetch } from './apiClient';
import type { AssignmentCreate, AssignmentOut } from '../types/models';

export function listAssignments(siteId: number): Promise<AssignmentOut[]> {
  return apiFetch<AssignmentOut[]>('/api/v1/sites/' + siteId + '/assignments');
}

export function createAssignment(siteId: number, payload: AssignmentCreate): Promise<AssignmentOut> {
  return apiFetch<AssignmentOut>('/api/v1/sites/' + siteId + '/assignments', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function endAssignment(siteId: number, assignmentId: number): Promise<AssignmentOut> {
  return apiFetch<AssignmentOut>(
    '/api/v1/sites/' + siteId + '/assignments/' + assignmentId + '/end',
    { method: 'POST' }
  );
}
