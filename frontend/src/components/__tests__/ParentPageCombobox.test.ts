import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import ParentPageCombobox from "../ParentPageCombobox.vue";

const pages = [
  { id: 1, slug: "getting-started", title: "Getting Started", parent_id: null },
  { id: 2, slug: "installation", title: "Installation", parent_id: 1 },
  { id: 3, slug: "billing", title: "Billing", parent_id: null },
];

describe("ParentPageCombobox", () => {
  it("shows indented options for child pages when the input is focused", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    expect(wrapper.find('[data-testid="parent-combobox-option-1"]').text()).toBe("Getting Started");
    expect(wrapper.find('[data-testid="parent-combobox-option-2"]').text()).toContain("Installation");
    expect(wrapper.find('[data-testid="parent-combobox-option-2"]').text()).not.toBe("Installation");
  });

  it("filters options by typed text", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    const input = wrapper.find('[data-testid="parent-combobox-input"]');
    await input.trigger("focus");
    await input.setValue("bill");
    expect(wrapper.find('[data-testid="parent-combobox-option-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="parent-combobox-option-1"]').exists()).toBe(false);
  });

  it("emits update:modelValue with the page id when an option is clicked", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-2"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([2]);
  });

  it("emits null when the no-parent option is clicked", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: 1 } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-none"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([null]);
  });
});
