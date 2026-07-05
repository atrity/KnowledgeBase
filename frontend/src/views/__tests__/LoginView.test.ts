import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import LoginView from "../LoginView.vue";
import { apiClient } from "../../api/client";

const pushMock = vi.fn();

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { post: vi.fn(), get: vi.fn() } };
});

describe("LoginView", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    pushMock.mockClear();
  });

  it("redirects to /admin when the logged-in user has the admin role", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { access_token: "tok123" } });
    (apiClient.get as any).mockResolvedValueOnce({
      data: { id: 1, email: "admin@example.com", roles: ["admin"] },
    });

    const wrapper = mount(LoginView);
    await wrapper.find('input[type="email"]').setValue("admin@example.com");
    await wrapper.find('input[type="password"]').setValue("pw");
    await wrapper.find("form").trigger("submit.prevent");
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(pushMock).toHaveBeenCalledWith("/admin");
  });

  it("redirects to / when the logged-in user has no elevated role", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { access_token: "tok456" } });
    (apiClient.get as any).mockResolvedValueOnce({
      data: { id: 2, email: "viewer@example.com", roles: [] },
    });

    const wrapper = mount(LoginView);
    await wrapper.find('input[type="email"]').setValue("viewer@example.com");
    await wrapper.find('input[type="password"]').setValue("pw");
    await wrapper.find("form").trigger("submit.prevent");
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(pushMock).toHaveBeenCalledWith("/");
  });
});
