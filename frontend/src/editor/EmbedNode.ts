import { Node, mergeAttributes } from "@tiptap/core";

declare module "@tiptap/core" {
  interface Commands<ReturnType> {
    iframeEmbed: {
      setIframeEmbed: (options: { src: string }) => ReturnType;
    };
  }
}

export const EmbedNode = Node.create({
  name: "iframeEmbed",
  group: "block",
  atom: true,

  addAttributes() {
    return {
      src: { default: null },
    };
  },

  parseHTML() {
    return [
      {
        tag: 'iframe:not([src*="youtube.com"]):not([src*="youtube-nocookie.com"]):not([src*="player.vimeo.com"])',
      },
    ];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "iframe",
      mergeAttributes(
        {
          width: "100%",
          height: "480",
          frameborder: "0",
          allowfullscreen: "true",
        },
        HTMLAttributes,
      ),
    ];
  },

  addCommands() {
    return {
      setIframeEmbed:
        (options) =>
        ({ commands }) =>
          commands.insertContent({ type: this.name, attrs: options }),
    };
  },
});
