/**
 * Conversor entre o formato BlockNote (ProseMirror) e o formato AppFlowy Tree.
 * Referência: frontend/rust-lib/flowy-document/src/parser/document_data_parser.rs
 */
import type { BlockNode, DeltaOp } from "../types/document";

// ──────────────────────────────────────────────────────────────────────────────
// AppFlowy → BlockNote
// ──────────────────────────────────────────────────────────────────────────────

export function appflowyToBlocknote(tree: BlockNode): unknown[] {
  const children = tree.children ?? [];
  return children.map(blockToBlocknote);
}

function blockToBlocknote(block: BlockNode): unknown {
  const data = (block.data ?? {}) as Record<string, unknown>;
  const delta = Array.isArray(data["delta"]) ? (data["delta"] as DeltaOp[]) : [];
  const inlineContent = deltaToInlineContent(delta);
  const nestedChildren = (block.children ?? []).map(blockToBlocknote);

  switch (block.type) {
    case "heading":
      return {
        type: "heading",
        props: { level: (data["level"] as 1 | 2 | 3) ?? 1 },
        content: inlineContent,
        children: [],
      };

    case "bulleted_list":
      return {
        type: "bulletListItem",
        content: inlineContent,
        children: nestedChildren,
      };

    case "numbered_list":
      return {
        type: "numberedListItem",
        content: inlineContent,
        children: nestedChildren,
      };

    case "todo_list":
      return {
        type: "checkListItem",
        props: { checked: (data["checked"] as boolean) ?? false },
        content: inlineContent,
        children: nestedChildren,
      };

    case "toggle_list":
      return {
        type: "toggle",
        content: inlineContent,
        children: nestedChildren,
      };

    case "quote":
      return {
        type: "blockquote",
        content: inlineContent,
        children: [],
      };

    case "callout":
      return {
        type: "callout",
        props: { emoji: (data["icon"] as string) ?? "💡" },
        content: inlineContent,
        children: [],
      };

    case "code":
      return {
        type: "codeBlock",
        props: { language: (data["language"] as string) ?? "plain" },
        content: inlineContent,
        children: [],
      };

    case "image":
      return {
        type: "image",
        props: {
          url: (data["url"] as string) ?? "",
          caption: "",
          previewWidth: (data["width"] as number) ?? 512,
        },
        children: [],
      };

    case "math_equation":
      return {
        type: "mathBlock",
        props: { formula: (data["formula"] as string) ?? "" },
        children: [],
      };

    case "divider":
      return { type: "horizontalRule", content: [], children: [] };

    case "paragraph":
    default:
      return {
        type: "paragraph",
        content: inlineContent,
        children: nestedChildren,
      };
  }
}

function deltaToInlineContent(delta: DeltaOp[]): unknown[] {
  return delta.map((op) => {
    const attrs = op.attributes ?? {};
    const styles: Record<string, unknown> = {};

    if (attrs.bold) styles["bold"] = true;
    if (attrs.italic) styles["italic"] = true;
    if (attrs.underline) styles["underline"] = true;
    if (attrs.strikethrough) styles["strike"] = true;
    if (attrs.code) styles["code"] = true;
    if (attrs.font_color) styles["textColor"] = attrs.font_color;
    if (attrs.bg_color) styles["backgroundColor"] = attrs.bg_color;

    if (attrs.href) {
      return {
        type: "link",
        href: attrs.href,
        content: [{ type: "text", text: op.insert, styles }],
      };
    }
    return { type: "text", text: op.insert, styles };
  });
}

// ──────────────────────────────────────────────────────────────────────────────
// BlockNote → AppFlowy
// ──────────────────────────────────────────────────────────────────────────────

export function blocknoteToAppflowy(blocknoteBlocks: unknown[]): BlockNode {
  return {
    type: "page",
    data: {},
    children: (blocknoteBlocks as Record<string, unknown>[]).map(
      blocknoteBlockToAppflowy
    ),
  };
}

function blocknoteBlockToAppflowy(block: Record<string, unknown>): BlockNode {
  const props = (block["props"] as Record<string, unknown>) ?? {};
  const content = (block["content"] as unknown[]) ?? [];
  const children = (block["children"] as Record<string, unknown>[]) ?? [];
  const delta = inlineContentToDelta(content);

  switch (block["type"]) {
    case "heading":
      return {
        type: "heading",
        data: { level: (props["level"] as 1 | 2 | 3) ?? 1, delta },
      };

    case "bulletListItem":
      return {
        type: "bulleted_list",
        data: { delta },
        children: children.map(blocknoteBlockToAppflowy),
      };

    case "numberedListItem":
      return {
        type: "numbered_list",
        data: { delta },
        children: children.map(blocknoteBlockToAppflowy),
      };

    case "checkListItem":
      return {
        type: "todo_list",
        data: { checked: (props["checked"] as boolean) ?? false, delta },
        children: children.map(blocknoteBlockToAppflowy),
      };

    case "toggle":
      return {
        type: "toggle_list",
        data: { delta },
        children: children.map(blocknoteBlockToAppflowy),
      };

    case "blockquote":
      return { type: "quote", data: { delta } };

    case "callout":
      return {
        type: "callout",
        data: { icon: (props["emoji"] as string) ?? "💡", delta },
      };

    case "codeBlock":
      return {
        type: "code",
        data: { language: (props["language"] as string) ?? "plain", delta },
      };

    case "image":
      return {
        type: "image",
        data: {
          url: (props["url"] as string) ?? "",
          width: (props["previewWidth"] as number) ?? undefined,
        },
      };

    case "mathBlock":
      return {
        type: "math_equation",
        data: { formula: (props["formula"] as string) ?? "" },
      };

    case "horizontalRule":
      return { type: "divider" };

    case "paragraph":
    default:
      return {
        type: "paragraph",
        data: { delta },
        children: children.map(blocknoteBlockToAppflowy),
      };
  }
}

function inlineContentToDelta(content: unknown[]): DeltaOp[] {
  return (content as Record<string, unknown>[]).flatMap((item) => {
    if (item["type"] === "link") {
      const linkContent = (item["content"] as Record<string, unknown>[]) ?? [];
      return linkContent.map((c) => ({
        insert: (c["text"] as string) ?? "",
        attributes: {
          ...stylesToAttributes((c["styles"] as Record<string, unknown>) ?? {}),
          href: item["href"] as string,
        },
      }));
    }
    const styles = (item["styles"] as Record<string, unknown>) ?? {};
    const attrs = stylesToAttributes(styles);
    const op: DeltaOp = { insert: (item["text"] as string) ?? "" };
    if (attrs && Object.keys(attrs).length > 0) op.attributes = attrs;
    return [op];
  });
}

function stylesToAttributes(
  styles: Record<string, unknown>
): DeltaOp["attributes"] {
  const attrs: DeltaOp["attributes"] = {};
  if (styles["bold"]) attrs.bold = true;
  if (styles["italic"]) attrs.italic = true;
  if (styles["underline"]) attrs.underline = true;
  if (styles["strike"]) attrs.strikethrough = true;
  if (styles["code"]) attrs.code = true;
  if (styles["textColor"]) attrs.font_color = styles["textColor"] as string;
  if (styles["backgroundColor"]) attrs.bg_color = styles["backgroundColor"] as string;
  return Object.keys(attrs).length > 0 ? attrs : undefined;
}
