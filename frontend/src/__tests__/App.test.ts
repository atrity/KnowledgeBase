import { describe, it, expect, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import App from "../App.vue";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<div>home</div>" }, meta: { public: true } },
      { path: "/login", name: "login", component: { template: "<div>login</div>" } },
      { path: "/search", name: "search", component: { template: "<div>search</div>" } },
    ],
  });
}

describe("App", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("hides the NavBar on public routes", async () => {
    const router = makeRouter();
    router.push("/");
    await router.isReady();
    const wrapper = mount(App, { global: { plugins: [router] } });
    expect(wrapper.find("nav").exists()).toBe(false);
  });

  it("shows the NavBar on non-public routes", async () => {
    const router = makeRouter();
    router.push("/login");
    await router.isReady();
    const wrapper = mount(App, { global: { plugins: [router] } });
    expect(wrapper.find("nav").exists()).toBe(true);
  });
});
