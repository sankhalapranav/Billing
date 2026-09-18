// Maps a scheme_files.status value (schemes.py STATUS_STAGES) to a badge
// color class -- purely presentational, keeps the five-stage progress
// readable at a glance instead of one flat color for every status.
const STATUS_BADGE_CLASS: Record<string, string> = {
  being_prepared: "pk-badge--slate",
  presanction_received: "pk-badge--amber",
  set_installed: "pk-badge--blue",
  subsidy_claimed: "pk-badge--violet",
  subsidy_received: "pk-badge--teal",
};

export function statusBadgeClass(status: string): string {
  return STATUS_BADGE_CLASS[status] || "pk-badge--slate";
}
