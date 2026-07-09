import { createRouter, createWebHistory } from "vue-router";
import HomeView from "../views/HomeView.vue";
import LoginView from "../views/LoginView.vue";
import { useAuthStore } from "../stores/auth";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: HomeView, meta: { public: true } },
    { path: "/login", name: "login", component: LoginView },
    {
      path: "/pages/:slug",
      name: "page-detail",
      component: () => import("../views/PageView.vue"),
      meta: { public: true },
    },
    {
      path: "/preview/:theme",
      name: "preview-home",
      component: HomeView,
      meta: { public: true },
    },
    {
      path: "/preview/:theme/pages/:slug",
      name: "preview-page",
      component: () => import("../views/PageView.vue"),
      meta: { public: true },
    },
    {
      path: "/search",
      name: "search",
      component: () => import("../views/SearchView.vue"),
      meta: { public: true },
    },
    {
      path: "/editor",
      name: "editor",
      component: () => import("../views/EditorView.vue"),
      meta: { requiresRole: "editor" },
    },
    {
      path: "/editor/new",
      name: "editor-new-page",
      component: () => import("../views/AddPageView.vue"),
      meta: { requiresRole: "editor", backTo: "/editor" },
    },
    {
      path: "/editor/:pageId/edit",
      name: "editor-edit-page",
      component: () => import("../views/EditPageView.vue"),
      meta: { requiresRole: "editor", backTo: "/editor" },
    },
    {
      path: "/review",
      name: "review",
      component: () => import("../views/ReviewView.vue"),
      meta: { requiresRole: "reviewer" },
    },
    {
      path: "/review/:versionId",
      name: "review-detail",
      component: () => import("../views/ReviewDetailView.vue"),
      meta: { requiresRole: "reviewer" },
    },
    { path: "/admin", redirect: "/admin/users" },
    {
      path: "/admin/users",
      name: "admin-users",
      component: () => import("../views/AdminUsersView.vue"),
      meta: { requiresRole: "admin" },
    },
    {
      path: "/admin/pages",
      name: "admin-pages",
      component: () => import("../views/AdminPagesView.vue"),
      meta: { requiresRole: "admin" },
    },
    {
      path: "/admin/pages/new",
      name: "admin-new-page",
      component: () => import("../views/AddPageView.vue"),
      meta: { requiresRole: "admin", backTo: "/admin/pages" },
    },
    {
      path: "/admin/pages/:pageId/edit",
      name: "admin-edit-page",
      component: () => import("../views/EditPageView.vue"),
      meta: { requiresRole: "admin", backTo: "/admin/pages" },
    },
    {
      path: "/admin/failed-searches",
      name: "admin-failed-searches",
      component: () => import("../views/AdminFailedSearchesView.vue"),
      meta: { requiresRole: "admin" },
    },
    {
      path: "/admin/settings",
      name: "admin-settings",
      component: () => import("../views/AdminSettingsView.vue"),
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
