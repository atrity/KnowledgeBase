import { describe, it, expect } from "vitest";
import { buildBreadcrumb } from "../breadcrumb";
import type { PageSummary } from "../../stores/pages";

const tree: PageSummary[] = [
  { id: 1, slug: "install", title: "Install", parent_id: null },
  { id: 2, slug: "install-web", title: "Install on web", parent_id: 1 },
  { id: 3, slug: "install-web-wordpress", title: "WordPress", parent_id: 2 },
];

describe("buildBreadcrumb", () => {
  it("returns just the page itself when it has no parent", () => {
    expect(buildBreadcrumb(tree, tree[0])).toEqual([tree[0]]);
  });

  it("walks up through every ancestor in order", () => {
    expect(buildBreadcrumb(tree, tree[2])).toEqual([tree[0], tree[1], tree[2]]);
  });
});
