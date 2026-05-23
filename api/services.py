"""
Camada de serviço para operações de documento.

Converte entre o formato Tree (API) e o formato Flat (banco de dados),
espelhando a lógica do AppFlowy (document_data_parser.rs).
"""
import uuid
from typing import Optional
from .models import Document, Block, ChildrenOrder, ExternalText, DocumentSnapshot


# ──────────────────────────────────────────────────────────────────────────────
# Conversão Tree → Banco
# ──────────────────────────────────────────────────────────────────────────────

INITIAL_DOCUMENT = {
    "type": "page",
    "data": {},
    "children": [{"type": "paragraph", "data": {"delta": []}}],
}


def tree_to_document(document: Document, tree: dict) -> None:
    """
    Persiste um documento no formato Tree no banco.
    Apaga todos os blocos anteriores antes de recriar.
    """
    document.blocks.all().delete()
    document.children_orders.all().delete()
    document.external_texts.all().delete()
    _persist_node(document, tree, parent_id="")


def _persist_node(document: Document, node: dict, parent_id: str) -> str:
    block_id = str(uuid.uuid4())
    ty = node.get("type", "paragraph")
    raw_data = dict(node.get("data") or {})
    external_id = None

    delta = raw_data.pop("delta", None)
    if delta is not None:
        external_id = str(uuid.uuid4())
        ExternalText.objects.create(id=external_id, document=document, delta=delta)

    children_id = str(uuid.uuid4())
    Block.objects.create(
        id=block_id,
        document=document,
        ty=ty,
        data=raw_data,
        parent_id=parent_id,
        children_id=children_id,
        external_id=external_id,
        external_type="text" if external_id is not None else None,
    )

    child_ids = [
        _persist_node(document, child, parent_id=block_id)
        for child in (node.get("children") or [])
    ]
    ChildrenOrder.objects.create(
        id=children_id,
        document=document,
        ordered_block_ids=child_ids,
    )
    return block_id


# ──────────────────────────────────────────────────────────────────────────────
# Conversão Banco → Tree
# ──────────────────────────────────────────────────────────────────────────────

def document_to_tree(document: Document) -> dict:
    """Reconstrói o formato Tree a partir dos registros do banco."""
    blocks = {b.id: b for b in document.blocks.select_related().all()}
    children_map = {
        c.id: c.ordered_block_ids
        for c in document.children_orders.all()
    }
    text_map = {t.id: t.delta for t in document.external_texts.all()}

    def build_node(block: Block) -> dict:
        node: dict = {"type": block.ty}
        data = dict(block.data)
        if block.external_id and block.external_id in text_map:
            data["delta"] = text_map[block.external_id]
        if data:
            node["data"] = data
        child_ids = children_map.get(block.children_id, [])
        children = [build_node(blocks[cid]) for cid in child_ids if cid in blocks]
        if children:
            node["children"] = children
        return node

    page_block = next((b for b in blocks.values() if b.parent_id == ""), None)
    if not page_block:
        return {"type": "page", "data": {}, "children": []}
    return build_node(page_block)


# ──────────────────────────────────────────────────────────────────────────────
# Operações de bloco individual
# ──────────────────────────────────────────────────────────────────────────────

def insert_block(
    document: Document,
    parent_id: str,
    prev_id: Optional[str],
    block_data: dict,
) -> Block:
    """
    Insere um novo bloco no documento.
    - parent_id: bloco pai
    - prev_id: inserir após este bloco (None = inserir no início)
    - block_data: {"ty": "paragraph", "data": {"delta": [...]}}
    """
    ty = block_data.get("ty", "paragraph")
    raw_data = dict(block_data.get("data") or {})
    block_id = str(uuid.uuid4())
    children_id = str(uuid.uuid4())
    external_id = None

    delta = raw_data.pop("delta", None)
    if delta is not None:
        external_id = str(uuid.uuid4())
        ExternalText.objects.create(id=external_id, document=document, delta=delta)

    block = Block.objects.create(
        id=block_id,
        document=document,
        ty=ty,
        data=raw_data,
        parent_id=parent_id,
        children_id=children_id,
        external_id=external_id,
        external_type="text" if external_id is not None else None,
    )
    ChildrenOrder.objects.create(id=children_id, document=document, ordered_block_ids=[])

    parent_block = Block.objects.filter(document=document, id=parent_id).first()
    if parent_block:
        order = ChildrenOrder.objects.filter(id=parent_block.children_id).first()
        if order:
            ids = list(order.ordered_block_ids)
            if prev_id and prev_id in ids:
                idx = ids.index(prev_id)
                ids.insert(idx + 1, block_id)
            else:
                ids.insert(0, block_id)
            order.ordered_block_ids = ids
            order.save(update_fields=["ordered_block_ids"])

    return block


def update_block(document: Document, block_id: str, data: dict) -> Block:
    """Atualiza dados de um bloco existente."""
    block = Block.objects.get(id=block_id, document=document)
    raw_data = dict(data)
    delta = raw_data.pop("delta", None)

    if delta is not None:
        if block.external_id:
            ExternalText.objects.filter(id=block.external_id).update(delta=delta)
        else:
            ext_id = str(uuid.uuid4())
            ExternalText.objects.create(id=ext_id, document=document, delta=delta)
            block.external_id = ext_id
            block.external_type = "text"

    block.data.update(raw_data)
    block.save()
    return block


def delete_block(document: Document, block_id: str) -> None:
    """Deleta um bloco e seus filhos recursivamente."""
    block = Block.objects.filter(id=block_id, document=document).first()
    if not block:
        return

    # remover da lista de filhos do pai
    parent = Block.objects.filter(document=document, id=block.parent_id).first()
    if parent:
        order = ChildrenOrder.objects.filter(id=parent.children_id).first()
        if order:
            order.ordered_block_ids = [i for i in order.ordered_block_ids if i != block_id]
            order.save(update_fields=["ordered_block_ids"])

    _delete_subtree(document, block)


def _delete_subtree(document: Document, block: Block) -> None:
    order = ChildrenOrder.objects.filter(id=block.children_id).first()
    if order:
        for child_id in order.ordered_block_ids:
            child = Block.objects.filter(id=child_id, document=document).first()
            if child:
                _delete_subtree(document, child)
        order.delete()

    if block.external_id:
        ExternalText.objects.filter(id=block.external_id).delete()

    block.delete()


def move_block(
    document: Document,
    block_id: str,
    new_parent_id: str,
    prev_id: Optional[str],
) -> None:
    """Move um bloco para um novo pai/posição."""
    block = Block.objects.get(id=block_id, document=document)

    # remover da lista de filhos do pai atual
    old_parent = Block.objects.filter(document=document, id=block.parent_id).first()
    if old_parent:
        old_order = ChildrenOrder.objects.filter(id=old_parent.children_id).first()
        if old_order:
            old_order.ordered_block_ids = [i for i in old_order.ordered_block_ids if i != block_id]
            old_order.save(update_fields=["ordered_block_ids"])

    block.parent_id = new_parent_id
    block.save(update_fields=["parent_id"])

    new_parent = Block.objects.filter(document=document, id=new_parent_id).first()
    if new_parent:
        new_order = ChildrenOrder.objects.filter(id=new_parent.children_id).first()
        if new_order:
            ids = list(new_order.ordered_block_ids)
            if prev_id and prev_id in ids:
                ids.insert(ids.index(prev_id) + 1, block_id)
            else:
                ids.insert(0, block_id)
            new_order.ordered_block_ids = ids
            new_order.save(update_fields=["ordered_block_ids"])


# ──────────────────────────────────────────────────────────────────────────────
# Export
# ──────────────────────────────────────────────────────────────────────────────

def export_document(document: Document, fmt: str) -> str:
    tree = document_to_tree(document)
    if fmt == "json":
        import json
        return json.dumps(tree, ensure_ascii=False, indent=2)
    if fmt == "html":
        return _tree_to_html(tree)
    if fmt == "text":
        return _tree_to_text(tree)
    if fmt == "markdown":
        return _tree_to_markdown(tree)
    return ""


def _delta_to_text(delta: list) -> str:
    return "".join(op.get("insert", "") for op in delta)


def _tree_to_text(node: dict, depth: int = 0) -> str:
    lines = []
    data = node.get("data") or {}
    delta = data.get("delta", [])
    text = _delta_to_text(delta).strip()
    if text:
        lines.append("  " * depth + text)
    for child in node.get("children") or []:
        lines.append(_tree_to_text(child, depth + 1))
    return "\n".join(l for l in lines if l)


def _tree_to_html(node: dict) -> str:
    ty = node.get("type", "paragraph")
    data = node.get("data") or {}
    delta = data.get("delta", [])
    children_html = "".join(_tree_to_html(c) for c in node.get("children") or [])
    inner = _delta_to_html(delta)

    if ty == "page":
        return f"<article>{children_html}</article>"
    if ty == "heading":
        level = data.get("level", 1)
        return f"<h{level}>{inner}</h{level}>{children_html}"
    if ty == "paragraph":
        return f"<p>{inner}</p>{children_html}"
    if ty == "bulleted_list":
        return f"<ul><li>{inner}{children_html}</li></ul>"
    if ty == "numbered_list":
        return f"<ol><li>{inner}{children_html}</li></ol>"
    if ty == "todo_list":
        checked = "checked" if data.get("checked") else ""
        return f'<ul><li><input type="checkbox" {checked} disabled/> {inner}{children_html}</li></ul>'
    if ty == "code":
        lang = data.get("language", "")
        return f'<pre><code class="language-{lang}">{inner}</code></pre>'
    if ty == "quote":
        return f"<blockquote>{inner}</blockquote>"
    if ty == "callout":
        icon = data.get("icon", "")
        return f'<div class="callout">{icon} {inner}</div>'
    if ty == "image":
        url = data.get("url", "")
        return f'<img src="{url}" />'
    if ty == "divider":
        return "<hr/>"
    if ty == "math_equation":
        formula = data.get("formula", "")
        return f"<span class='math'>{formula}</span>"
    return f"<div>{inner}{children_html}</div>"


def _delta_to_html(delta: list) -> str:
    parts = []
    for op in delta:
        text = op.get("insert", "")
        attrs = op.get("attributes") or {}
        if attrs.get("href"):
            text = f'<a href="{attrs["href"]}">{text}</a>'
        if attrs.get("bold"):
            text = f"<strong>{text}</strong>"
        if attrs.get("italic"):
            text = f"<em>{text}</em>"
        if attrs.get("underline"):
            text = f"<u>{text}</u>"
        if attrs.get("strikethrough"):
            text = f"<s>{text}</s>"
        if attrs.get("code"):
            text = f"<code>{text}</code>"
        parts.append(text)
    return "".join(parts)


def _tree_to_markdown(node: dict, depth: int = 0) -> str:
    ty = node.get("type", "paragraph")
    data = node.get("data") or {}
    delta = data.get("delta", [])
    text = _delta_to_text(delta)
    children_md = "\n".join(
        _tree_to_markdown(c, depth + 1) for c in node.get("children") or []
    )

    if ty == "page":
        return children_md
    if ty == "heading":
        level = data.get("level", 1)
        return f"{'#' * level} {text}\n{children_md}"
    if ty == "paragraph":
        return f"{text}\n{children_md}"
    if ty == "bulleted_list":
        return f"- {text}\n{children_md}"
    if ty == "numbered_list":
        return f"1. {text}\n{children_md}"
    if ty == "todo_list":
        check = "[x]" if data.get("checked") else "[ ]"
        return f"- {check} {text}\n{children_md}"
    if ty == "code":
        lang = data.get("language", "")
        return f"```{lang}\n{text}\n```\n"
    if ty == "quote":
        return f"> {text}\n{children_md}"
    if ty == "divider":
        return "---\n"
    if ty == "math_equation":
        return f"$${data.get('formula', '')}$$\n"
    return f"{text}\n{children_md}"


# ──────────────────────────────────────────────────────────────────────────────
# Snapshots
# ──────────────────────────────────────────────────────────────────────────────

def create_snapshot(document: Document) -> DocumentSnapshot:
    tree = document_to_tree(document)
    return DocumentSnapshot.objects.create(document=document, data=tree)
