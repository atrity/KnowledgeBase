import { describe, it, expect, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import VersionHistory from "../VersionHistory.vue";
import { useAuthStore } from "../../stores/auth";

describe("VersionHistory", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("shows who published each version when published_by is set", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: "reviewer@example.com" },
        ],
      },
    });
    expect(wrapper.text()).toContain("published by reviewer@example.com");
  });

  it("omits the published-by text when published_by is null", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "published", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.text()).not.toContain("published by");
  });

  it("shows the rollback button on a superseded version for a reviewer", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["reviewer"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(true);
  });

  it("shows the rollback button on a superseded version for an admin", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["admin"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(true);
  });

  it("hides the rollback button for an anonymous visitor", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(false);
  });

  it("hides the rollback button for a logged-in editor", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["editor"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(false);
  });

  it("emits rollback with the version id when a rollback button is clicked", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["admin"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01", published_by: null },
          { id: 11, version_number: 2, status: "published", created_at: "2026-02-01", published_by: null },
        ],
      },
    });
    await wrapper.find('[data-testid="rollback-10"]').trigger("click");
    expect(wrapper.emitted("rollback")?.[0]).toEqual([10]);
  });
});
