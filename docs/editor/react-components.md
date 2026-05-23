# Componentes React — Critical Notes Editor

> Localização: `editor/src/`  
> Pacote npm: `@critical/notes-editor`

## Objetivo

Editor de blocos web compatível com o formato AppFlowy Document, para substituir o TipTap no módulo de Notes do `critical_br`.

---

## 1. Biblioteca Base

**BlockNote** (MIT license, baseado em ProseMirror/Tiptap v2)

```bash
npm install @blocknote/core @blocknote/react @blocknote/mantine
```

BlockNote usa um schema de blocos extensível e tem serialização/deserialização
para formatos customizados, tornando trivial mapear para o formato AppFlowy.

Alternativa: **Plate.js** (MIT, baseado em Slate) se maior customização for necessária.

---

## 2. Tipos TypeScript

```typescript
// editor/src/types/document.ts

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

export type BlockData =
  | ParagraphData
  | HeadingData
  | ListData
  | TodoData
  | CodeData
  | ImageData
  | CalloutData
  | MathData
  | Record<string, never>;

export interface ParagraphData {
  delta: DeltaOp[];
}

export interface HeadingData {
  level: 1 | 2 | 3;
  delta: DeltaOp[];
}

export interface ListData {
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

export interface DocumentData {
  id: string;
  title: string;
  owner_id: string;
  created_at: string;
  updated_at: string;
  content: BlockNode;
}
```

---

## 3. Hook `useDocument`

```typescript
// editor/src/hooks/useDocument.ts

import { useState, useEffect, useCallback } from "react";
import type { DocumentData, BlockNode } from "../types/document";

interface UseDocumentOptions {
  apiBaseUrl: string;
  token: string;
}

interface UseDocumentReturn {
  document: DocumentData | null;
  loading: boolean;
  error: string | null;
  save: (content: BlockNode) => Promise<void>;
  updateTitle: (title: string) => Promise<void>;
}

export function useDocument(
  documentId: string,
  options: UseDocumentOptions
): UseDocumentReturn {
  const [document, setDocument] = useState<DocumentData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const headers = {
    "Content-Type": "application/json",
    Authorization: `Bearer ${options.token}`,
  };

  useEffect(() => {
    setLoading(true);
    fetch(`${options.apiBaseUrl}/api/v1/documents/${documentId}/`, { headers })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data: DocumentData) => {
        setDocument(data);
        setError(null);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [documentId, options.apiBaseUrl, options.token]);

  const save = useCallback(
    async (content: BlockNode) => {
      const res = await fetch(
        `${options.apiBaseUrl}/api/v1/documents/${documentId}/`,
        {
          method: "PATCH",
          headers,
          body: JSON.stringify({ content }),
        }
      );
      if (!res.ok) throw new Error(`Save failed: HTTP ${res.status}`);
      const updated: DocumentData = await res.json();
      setDocument(updated);
    },
    [documentId, options.apiBaseUrl, options.token]
  );

  const updateTitle = useCallback(
    async (title: string) => {
      const res = await fetch(
        `${options.apiBaseUrl}/api/v1/documents/${documentId}/`,
        {
          method: "PATCH",
          headers,
          body: JSON.stringify({ title }),
        }
      );
      if (!res.ok) throw new Error(`Update title failed: HTTP ${res.status}`);
      const updated: DocumentData = await res.json();
      setDocument(updated);
    },
    [documentId, options.apiBaseUrl, options.token]
  );

  return { document, loading, error, save, updateTitle };
}
```

---

## 4. Componente `<AppFlowyEditor>`

```tsx
// editor/src/components/AppFlowyEditor.tsx

import React, { useCallback } from "react";
import { useCreateBlockNote } from "@blocknote/react";
import { BlockNoteView } from "@blocknote/mantine";
import "@blocknote/mantine/style.css";
import type { BlockNode } from "../types/document";
import { blocknoteToAppflowy, appflowyToBlocknote } from "../utils/converter";

interface AppFlowyEditorProps {
  document: BlockNode;
  onChange?: (content: BlockNode) => void;
  editable?: boolean;
  className?: string;
}

export function AppFlowyEditor({
  document,
  onChange,
  editable = true,
  className,
}: AppFlowyEditorProps) {
  const initialContent = appflowyToBlocknote(document);

  const editor = useCreateBlockNote({ initialContent });

  const handleChange = useCallback(() => {
    if (onChange) {
      const appflowyContent = blocknoteToAppflowy(editor.document);
      onChange(appflowyContent);
    }
  }, [editor, onChange]);

  return (
    <BlockNoteView
      editor={editor}
      editable={editable}
      onChange={handleChange}
      className={className}
    />
  );
}
```

---

## 5. Conversor BlockNote ↔ AppFlowy

```typescript
// editor/src/utils/converter.ts
// Mapeia entre o schema BlockNote e o formato AppFlowy Tree.

import type { BlockNode, DeltaOp } from "../types/document";

// BlockNote usa um formato próprio de rich text (ProseMirror-based).
// Aqui fazemos a ponte entre os dois formatos.

export function appflowyToBlocknote(tree: BlockNode): any[] {
  // Converte filhos do nó page para o formato BlockNote
  const children = tree.children ?? [];
  return children.map(blockToBlocknote);
}

function blockToBlocknote(block: BlockNode): any {
  const data = block.data ?? {};
  const delta = "delta" in data ? (data as any).delta as DeltaOp[] : [];
  const inlineContent = deltaToInlineContent(delta);

  switch (block.type) {
    case "heading":
      return {
        type: "heading",
        props: { level: ("level" in data ? (data as any).level : 1) as 1 | 2 | 3 },
        content: inlineContent,
        children: [],
      };

    case "bulleted_list":
      return {
        type: "bulletListItem",
        content: inlineContent,
        children: (block.children ?? []).map(blockToBlocknote),
      };

    case "numbered_list":
      return {
        type: "numberedListItem",
        content: inlineContent,
        children: (block.children ?? []).map(blockToBlocknote),
      };

    case "todo_list":
      return {
        type: "checkListItem",
        props: { checked: ("checked" in data ? (data as any).checked : false) as boolean },
        content: inlineContent,
        children: (block.children ?? []).map(blockToBlocknote),
      };

    case "code":
      return {
        type: "codeBlock",
        props: { language: ("language" in data ? (data as any).language : "plain") as string },
        content: inlineContent,
        children: [],
      };

    case "image":
      return {
        type: "image",
        props: {
          url: ("url" in data ? (data as any).url : "") as string,
          caption: "",
          previewWidth: ("width" in data ? (data as any).width : 512) as number,
        },
        children: [],
      };

    case "divider":
      return { type: "paragraph", content: [], children: [] };

    case "paragraph":
    default:
      return {
        type: "paragraph",
        content: inlineContent,
        children: (block.children ?? []).map(blockToBlocknote),
      };
  }
}

function deltaToInlineContent(delta: DeltaOp[]): any[] {
  return delta.map((op) => {
    const styles: Record<string, any> = {};
    if (op.attributes) {
      if (op.attributes.bold) styles.bold = true;
      if (op.attributes.italic) styles.italic = true;
      if (op.attributes.underline) styles.underline = true;
      if (op.attributes.strikethrough) styles.strike = true;
      if (op.attributes.code) styles.code = true;
      if (op.attributes.font_color) styles.textColor = op.attributes.font_color;
      if (op.attributes.bg_color) styles.backgroundColor = op.attributes.bg_color;
    }
    if (op.attributes?.href) {
      return { type: "link", href: op.attributes.href, content: [{ type: "text", text: op.insert, styles }] };
    }
    return { type: "text", text: op.insert, styles };
  });
}

export function blocknoteToAppflowy(blocknoteBlocks: any[]): BlockNode {
  return {
    type: "page",
    data: {},
    children: blocknoteBlocks.map(blocknoteBlockToAppflowy),
  };
}

function blocknoteBlockToAppflowy(block: any): BlockNode {
  const delta = inlineContentToDelta(block.content ?? []);

  switch (block.type) {
    case "heading":
      return { type: "heading", data: { level: block.props?.level ?? 1, delta }, children: [] };
    case "bulletListItem":
      return { type: "bulleted_list", data: { delta }, children: (block.children ?? []).map(blocknoteBlockToAppflowy) };
    case "numberedListItem":
      return { type: "numbered_list", data: { delta }, children: (block.children ?? []).map(blocknoteBlockToAppflowy) };
    case "checkListItem":
      return { type: "todo_list", data: { checked: block.props?.checked ?? false, delta }, children: (block.children ?? []).map(blocknoteBlockToAppflowy) };
    case "codeBlock":
      return { type: "code", data: { language: block.props?.language ?? "plain", delta }, children: [] };
    case "image":
      return { type: "image", data: { url: block.props?.url ?? "", width: block.props?.previewWidth }, children: [] };
    case "paragraph":
    default:
      return { type: "paragraph", data: { delta }, children: (block.children ?? []).map(blocknoteBlockToAppflowy) };
  }
}

function inlineContentToDelta(content: any[]): DeltaOp[] {
  return content.flatMap((item) => {
    if (item.type === "link") {
      return (item.content ?? []).map((c: any) => ({
        insert: c.text ?? "",
        attributes: { ...stylesToAttributes(c.styles ?? {}), href: item.href },
      }));
    }
    return [{ insert: item.text ?? "", attributes: stylesToAttributes(item.styles ?? {}) }];
  });
}

function stylesToAttributes(styles: Record<string, any>): DeltaOp["attributes"] {
  const attrs: DeltaOp["attributes"] = {};
  if (styles.bold) attrs.bold = true;
  if (styles.italic) attrs.italic = true;
  if (styles.underline) attrs.underline = true;
  if (styles.strike) attrs.strikethrough = true;
  if (styles.code) attrs.code = true;
  if (styles.textColor) attrs.font_color = styles.textColor;
  if (styles.backgroundColor) attrs.bg_color = styles.backgroundColor;
  return Object.keys(attrs).length > 0 ? attrs : undefined;
}
```

---

## 6. Uso no `critical_br`

```tsx
// Em critical_br: pages/notes/[id].tsx (Next.js)

import { useDocument } from "@critical/notes-editor";
import { AppFlowyEditor } from "@critical/notes-editor";

export default function NotePage({ documentId }: { documentId: string }) {
  const { document, loading, error, save } = useDocument(documentId, {
    apiBaseUrl: process.env.NEXT_PUBLIC_NOTES_API_URL!,
    token: session.accessToken,
  });

  if (loading) return <div>Carregando...</div>;
  if (error) return <div>Erro: {error}</div>;
  if (!document) return null;

  return (
    <div className="notes-container">
      <h1>{document.title}</h1>
      <AppFlowyEditor
        document={document.content}
        onChange={(content) => save(content)}
      />
    </div>
  );
}
```

---

## 7. package.json

```json
{
  "name": "@critical/notes-editor",
  "version": "1.0.0",
  "description": "Block editor baseado no formato AppFlowy para o critical_br",
  "license": "AGPL-3.0",
  "main": "dist/index.js",
  "types": "dist/index.d.ts",
  "exports": {
    ".": {
      "import": "./dist/index.js",
      "types": "./dist/index.d.ts"
    }
  },
  "files": ["dist"],
  "scripts": {
    "build": "tsc && vite build",
    "dev": "vite build --watch",
    "test": "vitest"
  },
  "peerDependencies": {
    "react": ">=18",
    "react-dom": ">=18"
  },
  "dependencies": {
    "@blocknote/core": "^0.29.0",
    "@blocknote/react": "^0.29.0",
    "@blocknote/mantine": "^0.29.0"
  },
  "devDependencies": {
    "typescript": "^5.0.0",
    "vite": "^5.0.0",
    "@types/react": "^18.0.0",
    "vitest": "^2.0.0"
  }
}
```

---

## 8. Exportações do pacote

```typescript
// editor/src/index.ts

export { AppFlowyEditor } from "./components/AppFlowyEditor";
export { useDocument } from "./hooks/useDocument";
export { appflowyToBlocknote, blocknoteToAppflowy } from "./utils/converter";
export type {
  DocumentData,
  BlockNode,
  BlockType,
  DeltaOp,
  BlockData,
} from "./types/document";
```
