import { useMemo, useState } from 'react';
import { Info } from 'lucide-react';
import { AIUsageFilters } from '@/components/platform/usage/AIUsageFilters';
import { AIUsageOverviewCards } from '@/components/platform/usage/AIUsageOverviewCards';
import { AIUsageTrendChart } from '@/components/platform/usage/AIUsageTrendChart';
import { AICostTrendChart } from '@/components/platform/usage/AICostTrendChart';
import { OrganizationUsageTable } from '@/components/platform/usage/OrganizationUsageTable';
import { FeatureUsageBreakdown } from '@/components/platform/usage/FeatureUsageBreakdown';
import { ModelUsageBreakdown } from '@/components/platform/usage/ModelUsageBreakdown';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import {
  filterAIUsageRecords,
  getAIUsageOverview,
  getAIUsageTrends,
  getFeatureUsage,
  getModelUsage,
  getOrganizationUsage,
  resolveDateBounds,
  toLocalDateKey,
  type DateRangeFilter,
} from '@/services/aiUsageService';

export function AIUsageCost() {
  const { data } = useAppData();
  const { isSuperAdmin, selectedOrgId, isReadOnly } = useAuth();

  // Defense-in-depth: never expose platform usage outside platform-level Super Admin context
  const isPlatformAuthorized = isSuperAdmin && !selectedOrgId && !isReadOnly;

  const todayKey = toLocalDateKey(new Date());
  const defaultMonthStart = toLocalDateKey(
    new Date(new Date().getFullYear(), new Date().getMonth(), 1)
  );

  const [dateFilter, setDateFilter] = useState<DateRangeFilter>({
    preset: 'this_month',
    customStart: defaultMonthStart,
    customEnd: todayKey,
  });
  // Local analytics filter — NEVER mutates AuthContext.selectedOrgId
  const [orgFilter, setOrgFilter] = useState<string>('all');

  const bounds = useMemo(() => resolveDateBounds(dateFilter), [dateFilter]);

  const filteredRecords = useMemo(() => {
    if (!isPlatformAuthorized) return [];
    return filterAIUsageRecords(data.aiUsageRecords, bounds, orgFilter);
  }, [bounds, data.aiUsageRecords, isPlatformAuthorized, orgFilter]);

  const overview = useMemo(
    () =>
      getAIUsageOverview(
        filteredRecords,
        isPlatformAuthorized ? data.aiUsageRecords : [],
        bounds,
        orgFilter
      ),
    [bounds, data.aiUsageRecords, filteredRecords, isPlatformAuthorized, orgFilter]
  );

  const trendPoints = useMemo(
    () => getAIUsageTrends(filteredRecords, bounds),
    [bounds, filteredRecords]
  );

  const orgRows = useMemo(
    () =>
      isPlatformAuthorized
        ? getOrganizationUsage(filteredRecords, data.organisations, orgFilter)
        : [],
    [data.organisations, filteredRecords, isPlatformAuthorized, orgFilter]
  );

  const featureRows = useMemo(
    () => getFeatureUsage(filteredRecords),
    [filteredRecords]
  );

  const modelRows = useMemo(
    () => getModelUsage(filteredRecords),
    [filteredRecords]
  );

  if (!isPlatformAuthorized) {
    return null;
  }

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            AI Usage &amp; Cost
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-0.5">
            Monitor AI consumption, token usage and estimated costs across all organisations.
          </p>
        </div>

        <div className="inline-flex items-center gap-2 rounded-md border border-primary/25 bg-primary-container/50 px-3 py-2 text-on-primary-container">
          <Info className="w-4 h-4 shrink-0 text-primary" aria-hidden="true" />
          <span className="font-body text-[12px]">
            All AI usage and cost estimates are simulated for demonstration purposes.
          </span>
        </div>
      </header>

      <AIUsageFilters
        dateFilter={dateFilter}
        dateError={bounds.error}
        orgFilter={orgFilter}
        organisations={data.organisations}
        onDateFilterChange={setDateFilter}
        onOrgFilterChange={setOrgFilter}
        onClearFilters={() => {
          setDateFilter({
            preset: 'this_month',
            customStart: defaultMonthStart,
            customEnd: todayKey,
          });
          setOrgFilter('all');
        }}
      />

      <AIUsageOverviewCards overview={overview} />

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <AIUsageTrendChart data={trendPoints} />
        <AICostTrendChart data={trendPoints} />
      </section>

      <OrganizationUsageTable rows={orgRows} />

      <FeatureUsageBreakdown rows={featureRows} />

      <ModelUsageBreakdown rows={modelRows} />
    </div>
  );
}
