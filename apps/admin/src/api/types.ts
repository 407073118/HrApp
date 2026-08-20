export type AdminUser = {
  id: string;
  username: string;
  full_name: string | null;
  clearance_level: number;
  is_active: boolean;
  roles: string[];
  permissions: string[];
};

export type AdminSession = {
  accessToken: string;
  refreshToken: string;
  user: AdminUser;
};

export type BriefSection = {
  name: string;
  items: string[];
};

export type BriefSource = {
  filename: string;
  sha256: string;
};

export type BriefPayload = {
  summary: string;
  highlights: string[];
  sections: BriefSection[];
  source?: BriefSource | null;
};

export type BriefStatus = 'draft' | 'reviewing' | 'published' | 'archived';

export type BriefRead = {
  id: string;
  title: string;
  brief_date: string;
  summary: string;
  payload: BriefPayload;
  classification: 'internal' | 'core' | 'restricted';
  classification_level: number;
  status: BriefStatus;
  version: number;
  source_sha256?: string | null;
  source_filename?: string | null;
  source_storage_key?: string | null;
  source_size_bytes?: number | null;
  author_id: string;
  reviewer_id: string | null;
  publisher_id: string | null;
  archived_by: string | null;
  review_requested_at: string | null;
  published_at: string | null;
  archived_at: string | null;
  review_notes: string | null;
  archive_reason: string | null;
  created_at: string;
  updated_at: string;
};

export type BriefListResponse = {
  items: BriefRead[];
  total: number;
  page: number;
  page_size: number;
};

export type AdminBriefListFilters = {
  page?: number;
  pageSize?: number;
  query?: string;
  status?: BriefStatus;
  dateFrom?: string;
  dateTo?: string;
};

export type UploadBriefOptions = {
  briefDate?: string;
  title?: string;
  classification?: 'internal' | 'core' | 'restricted';
};

export type ApiErrorPayload = {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
};

export type TokenPairResponse = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: AdminUser;
};
