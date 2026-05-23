# Modelos Django — Critical_notes

> Localização dos arquivos: `api/models.py`, `api/serializers.py`, `api/views.py`, `api/urls.py`

## Objetivo

Modelar o formato de documento AppFlowy em um banco de dados relacional (PostgreSQL/SQLite),
expondo operações via Django REST Framework.

---

## 1. Diagrama de Relações

```
User (Django auth)
  └── Document (1:N)
        ├── Block (1:N) — blocos de conteúdo
        ├── ChildrenOrder (1:N) — ordem dos filhos de cada bloco
        ├── ExternalText (1:N) — deltas de texto (separados para diff eficiente)
        └── DocumentSnapshot (1:N) — histórico de versões
```

---

## 2. Definição dos Modelos

```python
import uuid
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

BLOCK_TYPES = [
    ("page",          "Page"),
    ("paragraph",     "Paragraph"),
    ("heading",       "Heading"),
    ("bulleted_list", "Bulleted List"),
    ("numbered_list", "Numbered List"),
    ("todo_list",     "Todo List"),
    ("toggle_list",   "Toggle List"),
    ("quote",         "Quote"),
    ("callout",       "Callout"),
    ("code",          "Code"),
    ("image",         "Image"),
    ("math_equation", "Math Equation"),
    ("divider",       "Divider"),
]


class Document(models.Model):
    """Raiz de um documento de notes."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255, blank=True, default="")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="documents")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title or 'Sem título'} ({self.id})"


class Block(models.Model):
    """
    Um bloco de conteúdo dentro de um documento.
    Espelha o BlockPB do AppFlowy (entities.rs).
    """
    id = models.CharField(primary_key=True, max_length=36)  # UUID como string
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="blocks")
    ty = models.CharField(max_length=50, choices=BLOCK_TYPES)
    data = models.JSONField(default=dict)
    # parent_id e children_id são referências por string (não FK)
    # para manter compatibilidade com o formato AppFlowy
    parent_id = models.CharField(max_length=36, blank=True, default="")
    children_id = models.CharField(max_length=36, blank=True, default="")
    # external_id referencia ExternalText.id (somente blocos de texto)
    external_id = models.CharField(max_length=36, blank=True, null=True)
    external_type = models.CharField(max_length=20, blank=True, null=True)  # sempre "text"

    class Meta:
        indexes = [
            models.Index(fields=["document", "parent_id"]),
        ]

    def __str__(self):
        return f"Block {self.ty} ({self.id[:8]})"


class ChildrenOrder(models.Model):
    """
    Mantém a ordem dos filhos de um bloco.
    Espelha meta.children_map do formato AppFlowy.
    """
    id = models.CharField(primary_key=True, max_length=36)  # = Block.children_id
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="children_orders")
    ordered_block_ids = models.JSONField(default=list)  # lista ordenada de IDs de blocos filhos

    def __str__(self):
        return f"ChildrenOrder {self.id[:8]} ({len(self.ordered_block_ids)} filhos)"


class ExternalText(models.Model):
    """
    Armazena o delta de texto de um bloco.
    Separado do Block para facilitar diff e otimização de updates.
    Espelha meta.text_map do formato AppFlowy.
    """
    id = models.CharField(primary_key=True, max_length=36)  # = Block.external_id
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="external_texts")
    delta = models.JSONField(default=list)  # lista de DeltaOp

    def __str__(self):
        return f"ExternalText {self.id[:8]}"


class DocumentSnapshot(models.Model):
    """
    Snapshot (versão) completa de um documento.
    Permite histórico e restore de versões.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="snapshots")
    data = models.JSONField()  # documento completo no formato Tree
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Snapshot {self.document_id} @ {self.created_at}"
```

---

## 3. Serializers

```python
from rest_framework import serializers
from .models import Document, Block, ChildrenOrder, ExternalText, DocumentSnapshot


class DeltaOpSerializer(serializers.Serializer):
    insert = serializers.CharField()
    attributes = serializers.DictField(required=False, default=dict)


class BlockNodeSerializer(serializers.Serializer):
    """Serializer recursivo para o formato Tree."""
    type = serializers.CharField()
    data = serializers.DictField(required=False, default=dict)
    children = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        default=list,
    )


class DocumentSerializer(serializers.ModelSerializer):
    content = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ["id", "title", "owner_id", "created_at", "updated_at", "content"]
        read_only_fields = ["id", "owner_id", "created_at", "updated_at"]

    def get_content(self, obj):
        from .services import document_to_tree
        return document_to_tree(obj)


class DocumentCreateSerializer(serializers.ModelSerializer):
    content = serializers.DictField(required=False, allow_null=True)

    class Meta:
        model = Document
        fields = ["title", "content"]


class BlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = Block
        fields = ["id", "document", "ty", "data", "parent_id", "children_id", "external_id"]
        read_only_fields = ["id", "document"]


class SnapshotMetaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentSnapshot
        fields = ["id", "document_id", "created_at"]
```

---

## 4. Camada de Serviço

```python
# api/services.py

import uuid
from typing import Optional
from .models import Document, Block, ChildrenOrder, ExternalText


def document_to_tree(document: Document) -> dict:
    """Converte um Document do banco para o formato Tree."""
    blocks = {b.id: b for b in document.blocks.all()}
    children_orders = {c.id: c.ordered_block_ids for c in document.children_orders.all()}
    texts = {t.id: t.delta for t in document.external_texts.all()}

    def build_node(block: Block) -> dict:
        node = {"type": block.ty}
        data = dict(block.data)
        if block.external_id and block.external_id in texts:
            data["delta"] = texts[block.external_id]
        if data:
            node["data"] = data
        child_ids = children_orders.get(block.children_id, [])
        children = [build_node(blocks[cid]) for cid in child_ids if cid in blocks]
        if children:
            node["children"] = children
        return node

    page_block = next((b for b in blocks.values() if b.parent_id == ""), None)
    if not page_block:
        return {"type": "page", "data": {}, "children": []}
    return build_node(page_block)


def tree_to_document(document: Document, tree: dict) -> None:
    """
    Persiste um documento no formato Tree no banco de dados.
    Limpa blocos existentes antes de recriar.
    """
    document.blocks.all().delete()
    document.children_orders.all().delete()
    document.external_texts.all().delete()

    def persist_node(node: dict, parent_id: str = "") -> str:
        block_id = str(uuid.uuid4())
        ty = node.get("type", "paragraph")
        data = dict(node.get("data") or {})
        external_id = None

        delta = data.pop("delta", None)
        if delta is not None:
            external_id = str(uuid.uuid4())
            ExternalText.objects.create(
                id=external_id,
                document=document,
                delta=delta,
            )

        children_id = str(uuid.uuid4())
        Block.objects.create(
            id=block_id,
            document=document,
            ty=ty,
            data=data,
            parent_id=parent_id,
            children_id=children_id,
            external_id=external_id,
            external_type="text" if external_id else None,
        )

        child_ids = []
        for child in node.get("children") or []:
            child_id = persist_node(child, parent_id=block_id)
            child_ids.append(child_id)

        ChildrenOrder.objects.create(
            id=children_id,
            document=document,
            ordered_block_ids=child_ids,
        )
        return block_id

    persist_node(tree)
```

---

## 5. ViewSets

```python
# api/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Document, Block, DocumentSnapshot
from .serializers import DocumentSerializer, DocumentCreateSerializer, SnapshotMetaSerializer
from .services import document_to_tree, tree_to_document
import uuid


class DocumentViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = DocumentSerializer

    def get_queryset(self):
        return Document.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        content = self.request.data.get("content")
        doc = serializer.save(owner=self.request.user)
        if content:
            tree_to_document(doc, content)
        else:
            # cria estrutura mínima: page + parágrafo vazio
            initial = {
                "type": "page",
                "data": {},
                "children": [{"type": "paragraph", "data": {"delta": []}}],
            }
            tree_to_document(doc, initial)

    @action(detail=True, methods=["post"], url_path="blocks")
    def insert_block(self, request, pk=None):
        document = self.get_object()
        parent_id = request.data.get("parent_id")
        prev_id = request.data.get("prev_id")
        block_data = request.data.get("block", {})

        if not parent_id or not block_data.get("ty"):
            return Response({"error": "parent_id e block.ty são obrigatórios"}, status=400)

        # delegar para serviço de operações de bloco
        from .services import insert_block
        block = insert_block(document, parent_id, prev_id, block_data)
        return Response({"id": block.id, "document_id": str(document.id)}, status=201)

    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        document = self.get_object()
        fmt = request.query_params.get("format", "json")
        from .services import export_document
        content = export_document(document, fmt)
        return Response({"format": fmt, "content": content})

    @action(detail=True, methods=["get"], url_path="snapshots")
    def list_snapshots(self, request, pk=None):
        document = self.get_object()
        snapshots = document.snapshots.all()
        return Response({"snapshots": SnapshotMetaSerializer(snapshots, many=True).data})
```

---

## 6. URLs

```python
# api/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DocumentViewSet

router = DefaultRouter()
router.register(r"documents", DocumentViewSet, basename="document")

urlpatterns = [
    path("v1/", include(router.urls)),
]
```

Incluir em `critical_br/urls.py`:
```python
path("api/", include("notes_api.urls")),
```

---

## 7. Migrations

```bash
python manage.py makemigrations notes_api
python manage.py migrate
```

---

## 8. Dependências (`api/requirements.txt`)

```
django>=4.2
djangorestframework>=3.15
django-cors-headers>=4.3
psycopg2-binary>=2.9  # PostgreSQL (ou omitir para SQLite em dev)
```
