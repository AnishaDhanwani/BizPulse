-- BizPulse Sprint 2: Multi-Tenant Business Workspaces, Datasets, Analysis Runs & RLS
-- Run this migration in your Supabase SQL Editor.

-- 1. Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 2. Tables
CREATE TABLE IF NOT EXISTS public.workspaces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL CHECK (char_length(trim(name)) >= 2),
    industry TEXT NOT NULL DEFAULT 'General',
    currency TEXT NOT NULL DEFAULT 'USD',
    timezone TEXT NOT NULL DEFAULT 'UTC',
    created_by UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.workspace_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'analyst', 'viewer')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_workspace_members_workspace_user UNIQUE (workspace_id, user_id)
);

CREATE TABLE IF NOT EXISTS public.datasets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (char_length(trim(name)) >= 1),
    file_type TEXT NOT NULL DEFAULT 'csv',
    record_count INTEGER NOT NULL CHECK (record_count >= 0),
    column_count INTEGER NOT NULL CHECK (column_count >= 0),
    uploaded_by UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.analysis_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES public.datasets(id) ON DELETE CASCADE,
    workspace_id UUID NOT NULL REFERENCES public.workspaces(id) ON DELETE CASCADE,
    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    findings JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Indexes
CREATE INDEX IF NOT EXISTS idx_workspaces_created_by
    ON public.workspaces(created_by);

CREATE INDEX IF NOT EXISTS idx_workspace_members_user_id
    ON public.workspace_members(user_id);

CREATE INDEX IF NOT EXISTS idx_workspace_members_workspace_id
    ON public.workspace_members(workspace_id);

CREATE INDEX IF NOT EXISTS idx_datasets_workspace_created
    ON public.datasets(workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_analysis_runs_workspace_created
    ON public.analysis_runs(workspace_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_analysis_runs_dataset_id
    ON public.analysis_runs(dataset_id);

-- 4. Helper Functions (SECURITY DEFINER to avoid recursive RLS lookups)
CREATE OR REPLACE FUNCTION public.is_workspace_member(ws_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.workspace_members
        WHERE workspace_id = ws_id
          AND user_id = auth.uid()
    );
$$;

CREATE OR REPLACE FUNCTION public.has_workspace_role(ws_id UUID, allowed_roles TEXT[])
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.workspace_members
        WHERE workspace_id = ws_id
          AND user_id = auth.uid()
          AND role = ANY(allowed_roles)
    );
$$;

-- 5. Automatically assign creator as 'owner' when a workspace is created
CREATE OR REPLACE FUNCTION public.handle_new_workspace()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.workspace_members (workspace_id, user_id, role)
    VALUES (NEW.id, NEW.created_by, 'owner')
    ON CONFLICT (workspace_id, user_id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_workspace_created ON public.workspaces;
CREATE TRIGGER on_workspace_created
    AFTER INSERT ON public.workspaces
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_workspace();

-- 6. RPCs for safe member lookup & invitation by email
CREATE OR REPLACE FUNCTION public.get_workspace_members_with_email(ws_id UUID)
RETURNS TABLE (
    id UUID,
    workspace_id UUID,
    user_id UUID,
    email TEXT,
    full_name TEXT,
    role TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public, auth
AS $$
BEGIN
    IF NOT public.is_workspace_member(ws_id) THEN
        RAISE EXCEPTION 'Access denied: not a member of this workspace' USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT
        wm.id,
        wm.workspace_id,
        wm.user_id,
        u.email::TEXT,
        COALESCE(u.raw_user_meta_data ->> 'full_name', '')::TEXT AS full_name,
        wm.role,
        wm.created_at
    FROM public.workspace_members wm
    JOIN auth.users u ON u.id = wm.user_id
    WHERE wm.workspace_id = ws_id
    ORDER BY wm.created_at ASC;
END;
$$;

CREATE OR REPLACE FUNCTION public.invite_workspace_member(
    ws_id UUID,
    member_email TEXT,
    member_role TEXT DEFAULT 'analyst'
)
RETURNS TABLE (
    id UUID,
    workspace_id UUID,
    user_id UUID,
    email TEXT,
    full_name TEXT,
    role TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    target_user_id UUID;
    target_email TEXT;
    target_name TEXT;
    inserted_row public.workspace_members%ROWTYPE;
BEGIN
    IF NOT public.has_workspace_role(ws_id, ARRAY['owner', 'admin']) THEN
        RAISE EXCEPTION 'Only workspace owners or admins can add members' USING ERRCODE = '42501';
    END IF;

    IF member_role NOT IN ('admin', 'analyst', 'viewer') THEN
        RAISE EXCEPTION 'Invalid role. Must be admin, analyst, or viewer.' USING ERRCODE = '22023';
    END IF;

    SELECT u.id, u.email::TEXT, COALESCE(u.raw_user_meta_data ->> 'full_name', '')::TEXT
    INTO target_user_id, target_email, target_name
    FROM auth.users u
    WHERE lower(u.email) = lower(trim(member_email))
    LIMIT 1;

    IF target_user_id IS NULL THEN
        RAISE EXCEPTION 'No registered user found with that email address.' USING ERRCODE = 'P0002';
    END IF;

    INSERT INTO public.workspace_members (workspace_id, user_id, role)
    VALUES (ws_id, target_user_id, member_role)
    ON CONFLICT (workspace_id, user_id)
    DO UPDATE SET role = EXCLUDED.role
    RETURNING * INTO inserted_row;

    RETURN QUERY
    SELECT
        inserted_row.id,
        inserted_row.workspace_id,
        inserted_row.user_id,
        target_email,
        target_name,
        inserted_row.role,
        inserted_row.created_at;
END;
$$;

-- 7. Enable Row Level Security (RLS)
ALTER TABLE public.workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analysis_runs ENABLE ROW LEVEL SECURITY;

-- 8. RLS Policies: workspaces
DROP POLICY IF EXISTS workspaces_select_member ON public.workspaces;
CREATE POLICY workspaces_select_member
    ON public.workspaces
    FOR SELECT
    TO authenticated
    USING (public.is_workspace_member(id) OR created_by = auth.uid());

DROP POLICY IF EXISTS workspaces_insert_creator ON public.workspaces;
CREATE POLICY workspaces_insert_creator
    ON public.workspaces
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() IS NOT NULL AND created_by = auth.uid());

DROP POLICY IF EXISTS workspaces_update_admin ON public.workspaces;
CREATE POLICY workspaces_update_admin
    ON public.workspaces
    FOR UPDATE
    TO authenticated
    USING (public.has_workspace_role(id, ARRAY['owner', 'admin']))
    WITH CHECK (public.has_workspace_role(id, ARRAY['owner', 'admin']));

DROP POLICY IF EXISTS workspaces_delete_owner ON public.workspaces;
CREATE POLICY workspaces_delete_owner
    ON public.workspaces
    FOR DELETE
    TO authenticated
    USING (public.has_workspace_role(id, ARRAY['owner']));

-- 9. RLS Policies: workspace_members
DROP POLICY IF EXISTS workspace_members_select_member ON public.workspace_members;
CREATE POLICY workspace_members_select_member
    ON public.workspace_members
    FOR SELECT
    TO authenticated
    USING (public.is_workspace_member(workspace_id));

DROP POLICY IF EXISTS workspace_members_insert_admin ON public.workspace_members;
CREATE POLICY workspace_members_insert_admin
    ON public.workspace_members
    FOR INSERT
    TO authenticated
    WITH CHECK (
        public.has_workspace_role(workspace_id, ARRAY['owner', 'admin'])
        AND role IN ('admin', 'analyst', 'viewer')
    );

DROP POLICY IF EXISTS workspace_members_update_admin ON public.workspace_members;
CREATE POLICY workspace_members_update_admin
    ON public.workspace_members
    FOR UPDATE
    TO authenticated
    USING (
        public.has_workspace_role(workspace_id, ARRAY['owner', 'admin'])
        AND role <> 'owner'
    )
    WITH CHECK (
        public.has_workspace_role(workspace_id, ARRAY['owner', 'admin'])
        AND role IN ('admin', 'analyst', 'viewer')
    );

DROP POLICY IF EXISTS workspace_members_delete_admin_or_self ON public.workspace_members;
CREATE POLICY workspace_members_delete_admin_or_self
    ON public.workspace_members
    FOR DELETE
    TO authenticated
    USING (
        role <> 'owner'
        AND (
            public.has_workspace_role(workspace_id, ARRAY['owner', 'admin'])
            OR user_id = auth.uid()
        )
    );

-- 10. RLS Policies: datasets
DROP POLICY IF EXISTS datasets_select_member ON public.datasets;
CREATE POLICY datasets_select_member
    ON public.datasets
    FOR SELECT
    TO authenticated
    USING (public.is_workspace_member(workspace_id));

DROP POLICY IF EXISTS datasets_insert_writer ON public.datasets;
CREATE POLICY datasets_insert_writer
    ON public.datasets
    FOR INSERT
    TO authenticated
    WITH CHECK (
        public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst'])
        AND uploaded_by = auth.uid()
    );

DROP POLICY IF EXISTS datasets_update_writer ON public.datasets;
CREATE POLICY datasets_update_writer
    ON public.datasets
    FOR UPDATE
    TO authenticated
    USING (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst']))
    WITH CHECK (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst']));

DROP POLICY IF EXISTS datasets_delete_admin ON public.datasets;
CREATE POLICY datasets_delete_admin
    ON public.datasets
    FOR DELETE
    TO authenticated
    USING (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin']));

-- 11. RLS Policies: analysis_runs
DROP POLICY IF EXISTS analysis_runs_select_member ON public.analysis_runs;
CREATE POLICY analysis_runs_select_member
    ON public.analysis_runs
    FOR SELECT
    TO authenticated
    USING (public.is_workspace_member(workspace_id));

DROP POLICY IF EXISTS analysis_runs_insert_writer ON public.analysis_runs;
CREATE POLICY analysis_runs_insert_writer
    ON public.analysis_runs
    FOR INSERT
    TO authenticated
    WITH CHECK (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst']));

DROP POLICY IF EXISTS analysis_runs_update_writer ON public.analysis_runs;
CREATE POLICY analysis_runs_update_writer
    ON public.analysis_runs
    FOR UPDATE
    TO authenticated
    USING (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst']))
    WITH CHECK (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin', 'analyst']));

DROP POLICY IF EXISTS analysis_runs_delete_admin ON public.analysis_runs;
CREATE POLICY analysis_runs_delete_admin
    ON public.analysis_runs
    FOR DELETE
    TO authenticated
    USING (public.has_workspace_role(workspace_id, ARRAY['owner', 'admin']));
