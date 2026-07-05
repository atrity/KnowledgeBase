import { describe, it, expect, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import NavBar from "../NavBar.vue";
import { useAuthStore } from "../../stores/auth";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<div />" } },
      { path: "/search", name: "search", component: { template: "<div />" } },
      { path: "/login", name: "login", component: { template: "<div />" } },
      { path: "/editor", name: "editor", component: { template: "<div />" } },
      { path: "/review", name: "review", component: { template: "<div />" } },
      { path: "/admin/users", name: "admin-users", component: { template: "<div />" } },
      { path: "/admin/pages", name: "admin-pages", component: { template: "<div />" } },
      { path: "/admin/failed-searches", name: "admin-failed-searches", component: { template: "<div />" } },
    ],
  });
}

describe("NavBar", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("shows only Home, Search, and Login for an anonymous visitor", async () => {
    const router = makeRouter();
    const wrapper = mount(NavBar, { global: { plugins: [router] } });
    await router.isReady();

    expect(wrapper.find('[data-testid="nav-home"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-search"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-login"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-editor"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-review"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-admin-users"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-admin-pages"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-admin-failed-searches"]').exists()).toBe(false);
  });

  it("shows the three admin links and a Logout button for an admin user", async () => {
    const router = makeRouter();
    const auth = useAuthStore();
    auth.accessToken = "tok123";
    auth.roles = ["admin"];

    const wrapper = mount(NavBar, { global: { plugins: [router] } });
    await router.isReady();

    expect(wrapper.find('[data-testid="nav-admin-users"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-admin-pages"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-admin-failed-searches"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nav-editor"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-review"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-login"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="nav-logout"]').exists()).toBe(true);
  });
});
