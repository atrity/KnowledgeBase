import type { PageSummary } from "../stores/pages";

export function buildBreadcrumb(tree: PageSummary[], current: PageSummary): PageSummary[] {
  const byId = new Map(tree.map((page) => [page.id, page]));
  const trail: PageSummary[] = [current];
  let parentId = current.parent_id;
  while (parentId != null) {
    const parent = byId.get(parentId);
    if (!parent) break;
    trail.unshift(parent);
    parentId = parent.parent_id;
  }
  return trail;
}
