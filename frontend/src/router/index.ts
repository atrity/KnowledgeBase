import { createRouter, createWebHistory } from "vue-router";
import HomeView from "../views/HomeView.vue";
import LoginView from "../views/LoginView.vue";
import { useAuthStore } from "../stores/auth";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: HomeView },
    { path: "/login", name: "login", component: LoginView },
    { path: "/pages/:slug", name: "page-detail", component: () => import("../views/PageView.vue") },
    { path: "/search", name: "search", component: () => import("../views/SearchView.vue") },
    {
      path: "/editor",
      name: "editor",
      component: () => import("../views/EditorView.vue"),
      meta: { requiresRole: "editor" },
    },
    {
      path: "/review",
      name: "review",
      component: () => import("../views/ReviewView.vue"),
      meta: { requiresRole: "reviewer" },
    },
    {
      path: "/admin",
      name: "admin",
      component: () => import("../views/AdminView.vue"),
      meta: { requiresRole: "admin" },
    },
  ],
});

router.beforeEach((to) => {
  const requiredRole = to.meta.requiresRole as string | undefined;
  if (!requiredRole) return true;
  const auth = useAuthStore();
  if (!auth.isAuthenticated) return { name: "login" };
  if (!auth.hasRole(requiredRole)) return { name: "home" };
  return true;
});
