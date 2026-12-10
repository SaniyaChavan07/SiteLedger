export interface NotificationOut {
  id: number;
  recipient_user_id: number;
  event_type: string;
  title: string;
  message: string;
  entity_type: string | null;
  entity_id: number | null;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
}

