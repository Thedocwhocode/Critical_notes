import React, { useCallback } from "react";
import { useCreateBlockNote } from "@blocknote/react";
import { BlockNoteView } from "@blocknote/mantine";
import "@blocknote/mantine/style.css";
import type { BlockNode } from "../types/document";
import { appflowyToBlocknote, blocknoteToAppflowy } from "../utils/converter";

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

  const editor = useCreateBlockNote({
    initialContent: initialContent.length > 0 ? (initialContent as Parameters<typeof useCreateBlockNote>[0]["initialContent"]) : undefined,
  });

  const handleChange = useCallback(() => {
    if (onChange) {
      onChange(blocknoteToAppflowy(editor.document as unknown[]));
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
