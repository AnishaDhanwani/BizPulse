import React, { createContext, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { supabase } from '../lib/supabaseClient.js';
import { useAuth } from '../hooks/useAuth.js';

export const WorkspaceContext = createContext(null);

function storageKey(userId) {
  return `bizpulse_active_workspace_${userId}`;
}

export function WorkspaceProvider({ children }) {
  const { user, loading: authLoading } = useAuth();
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const creatingRef = useRef(false);

  const refreshWorkspaces = useCallback(async () => {
    if (!user || !supabase) {
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      setLoading(false);
      return [];
    }

    setLoading(true);
    setError('');
    try {
      const { data, error: fetchErr } = await supabase
        .from('workspace_members')
        .select('role, workspaces(id, name, industry, currency, timezone, created_by, created_at)')
        .eq('user_id', user.id)
        .order('created_at', { ascending: true });

      if (fetchErr) throw fetchErr;

      const list = (data || [])
        .filter((row) => row.workspaces)
        .map((row) => ({
          ...row.workspaces,
          role: row.role,
        }));

      setWorkspaces(list);

      const savedId = localStorage.getItem(storageKey(user.id));
      const matched = list.find((w) => w.id === savedId) || list[0] || null;
      const nextId = matched?.id ?? null;
      setActiveWorkspaceId(nextId);
      if (nextId) {
        localStorage.setItem(storageKey(user.id), nextId);
      } else {
        localStorage.removeItem(storageKey(user.id));
      }
      return list;
    } catch (err) {
      setError(err?.message || 'Failed to load workspaces.');
      return [];
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      setLoading(false);
      return;
    }
    refreshWorkspaces();
  }, [authLoading, user, refreshWorkspaces]);

  const selectWorkspace = useCallback(
    (workspaceId) => {
      setActiveWorkspaceId(workspaceId);
      if (user && workspaceId) {
        localStorage.setItem(storageKey(user.id), workspaceId);
      }
    },
    [user]
  );

  const createWorkspace = useCallback(
    async ({ name, industry, currency, timezone }) => {
      if (!user || !supabase) throw new Error('You must be signed in to create a workspace.');
      if (creatingRef.current) {
        throw new Error('Workspace creation is already in progress.');
      }
      creatingRef.current = true;
      try {
        const { data, error: insertErr } = await supabase
          .from('workspaces')
          .insert({
            name: name.trim(),
            industry: industry.trim() || 'General',
            currency: currency.trim().toUpperCase() || 'USD',
            timezone: timezone.trim() || 'UTC',
            created_by: user.id,
          })
          .select()
          .single();

        if (insertErr) throw insertErr;

        await refreshWorkspaces();
        if (data?.id) {
          selectWorkspace(data.id);
        }
        return data;
      } finally {
        creatingRef.current = false;
      }
    },
    [user, refreshWorkspaces, selectWorkspace]
  );

  const updateWorkspace = useCallback(
    async (workspaceId, updates) => {
      if (!user || !supabase) throw new Error('Authentication required.');
      const payload = {};
      if (updates.name !== undefined) payload.name = updates.name.trim();
      if (updates.industry !== undefined) payload.industry = updates.industry.trim();
      if (updates.currency !== undefined) payload.currency = updates.currency.trim().toUpperCase();
      if (updates.timezone !== undefined) payload.timezone = updates.timezone.trim();

      const { data, error: updateErr } = await supabase
        .from('workspaces')
        .update(payload)
        .eq('id', workspaceId)
        .select()
        .single();

      if (updateErr) throw updateErr;
      await refreshWorkspaces();
      return data;
    },
    [user, refreshWorkspaces]
  );

  const deleteWorkspace = useCallback(
    async (workspaceId) => {
      if (!user || !supabase) throw new Error('Authentication required.');
      const { error: delErr } = await supabase
        .from('workspaces')
        .delete()
        .eq('id', workspaceId);

      if (delErr) throw delErr;
      await refreshWorkspaces();
    },
    [user, refreshWorkspaces]
  );

  const activeWorkspace = useMemo(
    () => workspaces.find((w) => w.id === activeWorkspaceId) || null,
    [workspaces, activeWorkspaceId]
  );

  const value = useMemo(
    () => ({
      workspaces,
      activeWorkspace,
      activeRole: activeWorkspace?.role || null,
      loading,
      error,
      selectWorkspace,
      refreshWorkspaces,
      createWorkspace,
      updateWorkspace,
      deleteWorkspace,
    }),
    [
      workspaces,
      activeWorkspace,
      loading,
      error,
      selectWorkspace,
      refreshWorkspaces,
      createWorkspace,
      updateWorkspace,
      deleteWorkspace,
    ]
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
