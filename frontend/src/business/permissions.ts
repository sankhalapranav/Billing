// Mirrors backend/app/services/permissions.py's default role->capability
// matrix, for UI gating only (hide a button/section a role can't use) --
// the backend is the real enforcement; this never needs to reflect a
// per-membership override, since getting that wrong here only costs a
// 403 after the click, not a security gap.
const ROLE_CAPABILITIES: Record<string, Set<string>> = {
  owner: new Set(["manage_staff", "manage_settings", "view_audit_log", "void_documents"]),
  manager: new Set(["manage_staff", "manage_settings", "view_audit_log"]),
  accountant: new Set(["view_audit_log"]),
  sales_executive: new Set(),
  storekeeper: new Set(),
  data_entry_operator: new Set(),
  operator: new Set(),
};

export function hasCapability(role: string | undefined, capability: string): boolean {
  if (!role) return false;
  if (role === "owner") return true;
  return ROLE_CAPABILITIES[role]?.has(capability) ?? false;
}
