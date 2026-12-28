import { createContext, useContext } from 'react';
import type {
  AuthSession,
  Organisation,
  OrganisationMembership,
  UserProfile,
  UserRole,
  ViewAsContext,
} from '@/types';

export interface AuthResult {
  ok: boolean;
  error?: string;
  redirectTo?: string;
}

export interface AuthContextValue {
  session: AuthSession | null;
  /** Real authenticated account — never replaced during org switching or View As. */
  authenticatedUser: UserProfile | null;
  /** Active user being displayed (viewed user in View As mode, otherwise authenticatedUser). */
  currentUser: UserProfile | null;
  effectiveUser: UserProfile | null;
  /** Effective role in the active organisation (null for Super Admin outside an org). */
  effectiveRole: UserRole | null;
  /** Currently active organisation ID (null for Super Admin on /platform with no org selected). */
  effectiveOrgId: string | null;
  selectedOrgId: string | null;
  selectedOrg: Organisation | null;
  viewAs: ViewAsContext | null;
  viewAsOrg: Organisation | null;
  /** Derived strictly from the authoritative account record's is_superadmin flag. */
  isSuperAdmin: boolean;
  /** True whenever Super Admin is inspecting a user in View As mode. */
  isReadOnly: boolean;
  isAuthenticated: boolean;
  /** User's memberships (for normal users or viewed user). */
  activeMemberships: OrganisationMembership[];
  login: (email: string, password: string) => AuthResult | Promise<AuthResult>;
  signup: (fullName: string, email: string, password: string, role?: UserRole) => AuthResult | Promise<AuthResult>;
  acceptInvite: (token: string, fullName: string, password: string) => AuthResult | Promise<AuthResult>;
  logout: () => void;
  updateCurrentUser: (patch: Partial<UserProfile>) => void | Promise<void>;
  enterOrganization: (orgId: string) => boolean;
  leaveOrganization: () => void;
  startViewAs: (userId: string, membershipId: string) => AuthResult;
  leaveViewAs: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside the providers');
  return ctx;
}
