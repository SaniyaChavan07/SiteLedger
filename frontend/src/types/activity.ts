export interface ActivityEntry {
  id: number;
  actor_user_id: number;
  action: string;
  entity_type: string;
  entity_id: number;
  description: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

