import { useRoute } from "vue-router";

export function usePageLink(): (slug: string) => string {
  const route = useRoute();
  return (slug: string) => {
    const theme = route.params.theme as string | undefined;
    return theme ? `/preview/${theme}/pages/${slug}` : `/pages/${slug}`;
  };
}
