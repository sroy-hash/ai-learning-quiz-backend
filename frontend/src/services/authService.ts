export interface DemoAccount {
  id: string;
  name: string;
  email: string;
  password: string;
  label: string;
  isSuperAdmin?: boolean;
}

export const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    id: 'u-admin',
    name: 'Sana Tiwari',
    email: 'sana@meridian.io',
    password: 'password123',
    label: 'Admin',
  },
  {
    id: 'u-trainer',
    name: 'Rohan Mehta',
    email: 'rohan@nisum.com',
    password: 'password123',
    label: 'Trainer',
  },
  {
    id: 'u-learner',
    name: 'Asha Kulkarni',
    email: 'asha@nisum.com',
    password: 'password123',
    label: 'Learner',
  },
  {
    id: 'u-superadmin',
    name: 'Platform Super Admin',
    email: 'superadmin@meridian.io',
    password: 'password123',
    label: 'Super Admin',
    isSuperAdmin: true,
  },
];

export function computeInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'ML';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function validateEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
}

export function isAccountActive(account: { accountStatus?: string; status?: string } | null | undefined): boolean {
  if (!account) return false;
  if (account.accountStatus === 'Inactive' || account.status === 'Inactive') return false;
  return true;
}
