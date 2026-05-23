export type BlockType =
  | "page"
  | "paragraph"
  | "heading"
  | "bulleted_list"
  | "numbered_list"
  | "todo_list"
  | "toggle_list"
  | "quote"
  | "callout"
  | "code"
  | "image"
  | "math_equation"
  | "divider";

export interface DeltaOp {
  insert: string;
  attributes?: {
    bold?: boolean;
    italic?: boolean;
    underline?: boolean;
    strikethrough?: boolean;
    code?: boolean;
    href?: string;
    font_color?: string;
    bg_color?: string;
    formula?: boolean;
  };
}

export interface BlockNode {
  type: BlockType;
  data?: BlockData;
  children?: BlockNode[];
}

export interface ParagraphData {
  delta: DeltaOp[];
}

export interface HeadingData {
  level: 1 | 2 | 3;
  delta: DeltaOp[];
}

export interface TodoData {
  checked: boolean;
  delta: DeltaOp[];
}

export interface CodeData {
  language: string;
  delta: DeltaOp[];
}

export interface ImageData {
  url: string;
  width?: number;
  height?: number;
  align?: "left" | "center" | "right";
}

export interface CalloutData {
  icon: string;
  delta: DeltaOp[];
}

export interface MathData {
  formula: string;
}

export type BlockData =
  | ParagraphData
  | HeadingData
  | TodoData
  | CodeData
  | ImageData
  | CalloutData
  | MathData
  | Record<string, unknown>;

export interface DocumentData {
  id: string;
  title: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
  content: BlockNode;
}

export interface UseDocumentOptions {
  apiBaseUrl: string;
  token: string;
}
