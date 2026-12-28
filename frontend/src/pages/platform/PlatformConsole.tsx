import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { PlatformOverviewCards } from '@/components/platform/PlatformOverviewCards';
import { OrganizationsTable } from '@/components/platform/OrganizationsTable';
import { PlatformAccountsTable } from '@/components/platform/PlatformAccountsTable';
import { CreateOrganizationModal } from '@/components/platform/CreateOrganizationModal';
import { AccountStatusDialog } from '@/components/platform/AccountStatusDialog';
import { MembershipSelectionModal } from '@/components/platform/MembershipSelectionModal';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import {
  getOrganizations,
  getPlatformAccounts,
  getPlatformOverview,
  type OrganizationRow,
  type PlatformAccountRow,
  type PlatformOverviewStats,
} from '@/services/platformService';
import type { AccountStatus } from '@/types';

export function PlatformConsole() {
  const { data, addOrganisation, setAccountStatus } = useAppData();
  const { authenticatedUser, enterOrganization, startViewAs } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  // Overview stats
  const [stats, setStats] = useState<PlatformOverviewStats | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState<string | null>(null);

  // Organisations table
  const [orgSearch, setOrgSearch] = useState('');
  const [debouncedOrgSearch, setDebouncedOrgSearch] = useState('');
  const [orgRows, setOrgRows] = useState<OrganizationRow[]>([]);
  const [orgLoading, setOrgLoading] = useState(true);
  const [orgError, setOrgError] = useState<string | null>(null);
  const [createOrgOpen, setCreateOrgOpen] = useState(false);

  // Accounts table
  const [accSearch, setAccSearch] = useState('');
  const [debouncedAccSearch, setDebouncedAccSearch] = useState('');
  const [accRows, setAccRows] = useState<PlatformAccountRow[]>([]);
  const [accLoading, setAccLoading] = useState(true);
  const [accError, setAccError] = useState<string | null>(null);

  // Dialogs
  const [statusTarget, setStatusTarget] = useState<{
    row: PlatformAccountRow;
    targetStatus: AccountStatus;
  } | null>(null);
  const [viewAsTarget, setViewAsTarget] = useState<PlatformAccountRow | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedOrgSearch(orgSearch), 180);
    return () => window.clearTimeout(t);
  }, [orgSearch]);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedAccSearch(accSearch), 180);
    return () => window.clearTimeout(t);
  }, [accSearch]);

  const loadOverview = useCallback(async () => {
    setStatsLoading(true);
    setStatsError(null);
    try {
      const next = await getPlatformOverview(data);
      setStats(next);
    } catch {
      setStatsError('Failed to load platform overview statistics.');
    } finally {
      setStatsLoading(false);
    }
  }, [data]);

  const loadOrgs = useCallback(async () => {
    setOrgLoading(true);
    setOrgError(null);
    try {
      const next = await getOrganizations(data, debouncedOrgSearch);
      setOrgRows(next);
    } catch {
      setOrgError('Failed to load organisations.');
    } finally {
      setOrgLoading(false);
    }
  }, [data, debouncedOrgSearch]);

  const loadAccounts = useCallback(async () => {
    setAccLoading(true);
    setAccError(null);
    try {
      const next = await getPlatformAccounts(
        data,
        authenticatedUser?.id ?? '',
        debouncedAccSearch
      );
      setAccRows(next);
    } catch {
      setAccError('Failed to load platform accounts.');
    } finally {
      setAccLoading(false);
    }
  }, [authenticatedUser?.id, data, debouncedAccSearch]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    void loadOrgs();
  }, [loadOrgs]);

  useEffect(() => {
    void loadAccounts();
  }, [loadAccounts]);

  const handleOpenOrg = (orgId: string) => {
    if (enterOrganization(orgId)) {
      navigate('/');
    }
  };

  const handleViewAsClick = (row: PlatformAccountRow) => {
    if (row.memberships.length === 0) {
      showToast('This account has no organisation membership to view.', 'warning');
      return;
    }
    if (row.memberships.length === 1) {
      const res = startViewAs(row.account.id, row.memberships[0].membership.id);
      if (res.ok) {
        navigate('/');
      } else {
        showToast(res.error ?? 'Could not enter View As mode.', 'error');
      }
      return;
    }
    setViewAsTarget(row);
  };

  const handleSelectMembership = (userId: string, membershipId: string) => {
    setViewAsTarget(null);
    const res = startViewAs(userId, membershipId);
    if (res.ok) {
      navigate('/');
    } else {
      showToast(res.error ?? 'Could not enter View As mode.', 'error');
    }
  };

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section id="overview" className="scroll-mt-20 flex flex-col gap-4">
        <header>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            Platform Overview
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-0.5">
            Manage organisations, accounts and learning activity across the entire platform.
          </p>
        </header>

        <PlatformOverviewCards
          stats={stats}
          loading={statsLoading}
          error={statsError}
          onRetry={() => void loadOverview()}
        />
      </section>

      <OrganizationsTable
        rows={orgRows}
        loading={orgLoading}
        error={orgError}
        search={orgSearch}
        onSearchChange={setOrgSearch}
        onRetry={() => void loadOrgs()}
        onOpenNewOrg={() => setCreateOrgOpen(true)}
        onOpenOrg={handleOpenOrg}
      />

      <PlatformAccountsTable
        rows={accRows}
        loading={accLoading}
        error={accError}
        search={accSearch}
        onSearchChange={setAccSearch}
        onRetry={() => void loadAccounts()}
        onViewAs={handleViewAsClick}
        onRequestStatusChange={(row, targetStatus) =>
          setStatusTarget({ row, targetStatus })
        }
      />

      <CreateOrganizationModal
        open={createOrgOpen}
        existingOrganisations={data.organisations}
        onClose={() => setCreateOrgOpen(false)}
        onCreated={(org) => {
          addOrganisation(org);
        }}
      />

      <AccountStatusDialog
        account={statusTarget?.row.account ?? null}
        targetStatus={statusTarget?.targetStatus ?? 'Inactive'}
        onClose={() => setStatusTarget(null)}
        onConfirm={() => {
          if (!statusTarget) return { ok: false, error: 'No account selected.' };
          return setAccountStatus(
            statusTarget.row.account.id,
            statusTarget.targetStatus
          );
        }}
      />

      <MembershipSelectionModal
        account={viewAsTarget?.account ?? null}
        memberships={viewAsTarget?.memberships ?? []}
        onClose={() => setViewAsTarget(null)}
        onSelect={handleSelectMembership}
      />
    </div>
  );
}
