-- BizPulse Sprint 3: Dataset Versioning, Analysis Run Snapshots & Private Storage
-- Run this migration in your Supabase SQL Editor AFTER 001_workspaces.sql.

-- 1. Enhance datasets table with versioning & storage metadata
ALTER TABLE public.datasets
    ADD COLUMN IF NOT EXISTS version_number INTEGER NOT NULL DEFAULT 1 CHECK (version_number >= 1),
    ADD COLUMN IF NOT EXISTS parent_dataset_id UUID REFERENCES public.datasets(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS logical_dataset_id UUID NOT NULL DEFAULT gen_random_uuid(),
    ADD COLUMN IF NOT EXISTS storage_path TEXT,
    ADD COLUMN IF NOT EXISTS file_size BIGINT NOT NULL DEFAULT 0 CHECK (file_size >= 0),
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'analyzed'
        CHECK (status IN ('uploading', 'analyzing', 'analyzed', 'failed'));

CREATE INDEX IF NOT EXISTS idx_datasets_workspace_logical_version
    ON public.datasets(workspace_id, logical_dataset_id, version_number DESC);

CREATE INDEX IF NOT EXISTS idx_datasets_parent_id
    ON public.datasets(parent_dataset_id);

-- 2. Enhance analysis_runs table with completion timestamp, summary, and metrics snapshot
ALTER TABLE public.analysis_runs
    ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS analysis_summary TEXT,
    ADD COLUMN IF NOT EXISTS metrics_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Backfill completed_at for existing completed runs
UPDATE public.analysis_runs
SET completed_at = created_at
WHERE status = 'completed' AND completed_at IS NULL;

-- 3. Create private Supabase Storage bucket for uploaded datasets
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'bizpulse-datasets',
    'bizpulse-datasets',
    false,
    52428800, -- 50 MB limit
    ARRAY[
        'text/csv',
        'application/csv',
        'application/vnd.ms-excel',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'application/octet-stream'
    ]
)
ON CONFLICT (id) DO UPDATE
SET public = false,
    file_size_limit = EXCLUDED.file_size_limit;

-- 4. Workspace-scoped Storage RLS policies on storage.objects
-- Storage path convention: <workspace_id>/<logical_dataset_id>/v<version>_<uuid>_<filename>
-- (storage.foldername(name))[1] extracts the leading <workspace_id> folder.

DROP POLICY IF EXISTS bizpulse_storage_select_member ON storage.objects;
CREATE POLICY bizpulse_storage_select_member
    ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'bizpulse-datasets'
        AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
        AND public.is_workspace_member(((storage.foldername(name))[1])::uuid)
    );

DROP POLICY IF EXISTS bizpulse_storage_insert_writer ON storage.objects;
CREATE POLICY bizpulse_storage_insert_writer
    ON storage.objects
    FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'bizpulse-datasets'
        AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
        AND public.has_workspace_role(((storage.foldername(name))[1])::uuid, ARRAY['owner', 'admin', 'analyst'])
    );

DROP POLICY IF EXISTS bizpulse_storage_delete_admin ON storage.objects;
CREATE POLICY bizpulse_storage_delete_admin
    ON storage.objects
    FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'bizpulse-datasets'
        AND (storage.foldername(name))[1] ~ '^[0-9a-fA-F-]{36}$'
        AND public.has_workspace_role(((storage.foldername(name))[1])::uuid, ARRAY['owner', 'admin'])
    );
