import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AdminUsersView from "../AdminUsersView.vue";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } };
});

describe("AdminUsersView", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("edits a user's email, password, and active status via the Edit form", async () => {
    (apiClient.get as any).mockResolvedValue({
      data: { users: [{ id: 1, email: "old@example.com", is_active: true, roles: [] }] },
    });
    (apiClient.patch as any).mockResolvedValueOnce({
      data: { id: 1, email: "new@example.com", is_active: false, roles: [] },
    });

    const wrapper = mount(AdminUsersView);
    await new Promise((resolve) => setTimeout(resolve, 0));
    await wrapper.vm.$nextTick();

    await wrapper.find('[data-testid="edit-user-1"]').trigger("click");
    await wrapper.find('[data-testid="email-input-1"]').setValue("new@example.com");
    await wrapper.find('[data-testid="password-input-1"]').setValue("newpassword1");
    await wrapper.find('[data-testid="active-checkbox-1"]').setValue(false);
    await wrapper.find('[data-testid="save-user-1"]').trigger("click");
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(apiClient.patch).toHaveBeenCalledWith("/admin/users/1", {
      email: "new@example.com",
      password: "newpassword1",
      is_active: false,
    });
  });
});
