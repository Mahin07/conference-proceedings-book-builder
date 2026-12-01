export type UniversityRole = "owner" | "editor" | "viewer";

const UNIVERSITY_ROLES: readonly UniversityRole[] = ["owner", "editor", "viewer"];

export function isUniversityRole(value: string | null | undefined): value is UniversityRole {
  return UNIVERSITY_ROLES.includes(value as UniversityRole);
}

/**
 * The backend grants every university member read access, but only OWNERs may change data
 * (uploads, front matter, formatting, deletes). The UI mirrors that so non-owners see a clear
 * read-only workspace instead of controls that would fail with 403. The server remains the
 * authority; this is a usability layer only.
 */
export function canEditBooks(role: string | null | undefined): boolean {
  return role === "owner";
}

export function roleLabel(role: string | null | undefined): string {
  if (role === "owner") return "Owner";
  if (role === "editor") return "Editor";
  if (role === "viewer") return "Viewer";
  return "Unknown";
}
