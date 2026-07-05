import { describe, it, expect, beforeEach, vi } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import PublicHero from "../PublicHero.vue";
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
    ],
  });
}

describe("PublicHero", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("shows only Login for an anonymous visitor", async () => {
    const router = makeRouter();
    const wrapper = mount(PublicHero, { global: { plugins: [router] } });
    await router.isReady();

    expect(wrapper.find('[data-testid="hero-login"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="hero-editor"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="hero-admin-users"]').exists()).toBe(false);
  });

  it("shows the Editor link and Logout for an editor", async () => {
    const router = makeRouter();
    const auth = useAuthStore();
    auth.accessToken = "tok123";
    auth.roles = ["editor"];

    const wrapper = mount(PublicHero, { global: { plugins: [router] } });
    await router.isReady();

    expect(wrapper.find('[data-testid="hero-editor"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="hero-login"]').exists()).toBe(false);
    expect(wrapper.find('[data-testid="hero-logout"]').exists()).toBe(true);
  });

  it("renders the greeting when provided", async () => {
    const router = makeRouter();
    const wrapper = mount(PublicHero, {
      props: { greeting: "Hello! How can we help?" },
      global: { plugins: [router] },
    });
    await router.isReady();
    expect(wrapper.text()).toContain("Hello! How can we help?");
  });

  it("gives the search input a visible background so it isn't invisible against the blue header", async () => {
    const router = makeRouter();
    const wrapper = mount(PublicHero, { global: { plugins: [router] } });
    await router.isReady();

    const input = wrapper.find('[data-testid="hero-search-input"]');
    expect(input.classes()).toContain("bg-white");
  });

  it("submitting the search form navigates to /search with the query", async () => {
    const router = makeRouter();
    const pushSpy = vi.spyOn(router, "push");
    const wrapper = mount(PublicHero, { global: { plugins: [router] } });
    await router.isReady();

    await wrapper.find('[data-testid="hero-search-input"]').setValue("install guide");
    await wrapper.find('[data-testid="hero-search-form"]').trigger("submit.prevent");

    expect(pushSpy).toHaveBeenCalledWith({ name: "search", query: { q: "install guide" } });
  });
});
