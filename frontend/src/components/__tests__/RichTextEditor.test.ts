import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import RichTextEditor from "../RichTextEditor.vue";

describe("RichTextEditor", () => {
  it("renders a toolbar with a bold button", async () => {
    const wrapper = mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
    await wrapper.vm.$nextTick();
    expect(wrapper.find('[data-testid="toolbar-bold"]').exists()).toBe(true);
  });
});
