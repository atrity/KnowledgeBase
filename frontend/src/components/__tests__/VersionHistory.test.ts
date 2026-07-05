import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import VersionHistory from "../VersionHistory.vue";

describe("VersionHistory", () => {
  it("emits rollback with the version id when a rollback button is clicked", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01" },
          { id: 11, version_number: 2, status: "published", created_at: "2026-02-01" },
        ],
      },
    });
    await wrapper.find('[data-testid="rollback-10"]').trigger("click");
    expect(wrapper.emitted("rollback")?.[0]).toEqual([10]);
  });
});
