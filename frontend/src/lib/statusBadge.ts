// Maps a scheme_files.status value (backend/app/services/status_pipeline.py)
// to a badge color class -- purely presentational. POCRA and MahaDBT/PMKSY
// follow different stage sequences (MahaDBT alone has selection_pending/
// documents_verified), so this covers every stage either scheme can reach,
// not just one shared five-stage list.
const STATUS_BADGE_CLASS: Record<string, string> = {
  being_prepared: "pk-badge--slate",
  selection_pending: "pk-badge--rose",
  presanction_received: "pk-badge--amber",
  documents_verified: "pk-badge--blue",
  tax_invoice_issued: "pk-badge--violet",
  set_installed: "pk-badge--blue",
  subsidy_claimed: "pk-badge--violet",
  subsidy_received: "pk-badge--teal",
};

export function statusBadgeClass(status: string): string {
  return STATUS_BADGE_CLASS[status] || "pk-badge--slate";
}
