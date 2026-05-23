from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Document, Block, DocumentSnapshot
from .serializers import (
    DocumentSerializer,
    DocumentCreateSerializer,
    DocumentUpdateSerializer,
    SnapshotMetaSerializer,
    SnapshotDetailSerializer,
)
from .services import (
    tree_to_document,
    document_to_tree,
    insert_block,
    update_block,
    delete_block,
    move_block,
    export_document,
    create_snapshot,
    INITIAL_DOCUMENT,
)


class DocumentViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Document.objects.filter(owner=self.request.user)

    def get_serializer_class(self):
        if self.action == "create":
            return DocumentCreateSerializer
        if self.action in ("partial_update", "update"):
            return DocumentUpdateSerializer
        return DocumentSerializer

    def create(self, request, *args, **kwargs):
        serializer = DocumentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data.pop("content", None)
        doc = serializer.save(owner=request.user)
        tree_to_document(doc, content or INITIAL_DOCUMENT)
        return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        doc = self.get_object()
        content = request.data.get("content")
        if content:
            create_snapshot(doc)
            tree_to_document(doc, content)

        serializer = DocumentUpdateSerializer(doc, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(DocumentSerializer(doc).data)

    # ── Blocos ──────────────────────────────────────────────────────────────

    @action(detail=True, methods=["post"], url_path="blocks")
    def insert_block_action(self, request, pk=None):
        doc = self.get_object()
        parent_id = request.data.get("parent_id")
        prev_id = request.data.get("prev_id")
        block_data = request.data.get("block")

        if not parent_id or not block_data or not block_data.get("ty"):
            return Response(
                {"error": "parent_id e block.ty são obrigatórios"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        block = insert_block(doc, parent_id, prev_id, block_data)
        return Response(
            {"id": block.id, "document_id": str(doc.id)},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"], url_path=r"blocks/(?P<block_id>[^/.]+)")
    def update_block_action(self, request, pk=None, block_id=None):
        doc = self.get_object()
        data = request.data.get("data")
        if data is None:
            return Response({"error": "data é obrigatório"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            block = update_block(doc, block_id, data)
        except Block.DoesNotExist:
            return Response({"error": "Bloco não encontrado"}, status=status.HTTP_404_NOT_FOUND)
        return Response({"id": block.id, "document_id": str(doc.id)})

    @action(detail=True, methods=["delete"], url_path=r"blocks/(?P<block_id>[^/.]+)")
    def delete_block_action(self, request, pk=None, block_id=None):
        doc = self.get_object()
        delete_block(doc, block_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="blocks/move")
    def move_block_action(self, request, pk=None):
        doc = self.get_object()
        block_id = request.data.get("block_id")
        new_parent_id = request.data.get("new_parent_id")
        prev_id = request.data.get("prev_id")

        if not block_id or not new_parent_id:
            return Response(
                {"error": "block_id e new_parent_id são obrigatórios"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        move_block(doc, block_id, new_parent_id, prev_id)
        return Response(DocumentSerializer(doc).data)

    # ── Export ───────────────────────────────────────────────────────────────

    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        doc = self.get_object()
        fmt = request.query_params.get("format", "json")
        if fmt not in ("json", "html", "text", "markdown"):
            return Response(
                {"error": "format deve ser: json, html, text ou markdown"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        content = export_document(doc, fmt)
        return Response({"format": fmt, "content": content})

    # ── Snapshots ────────────────────────────────────────────────────────────

    @action(detail=True, methods=["get"], url_path="snapshots")
    def list_snapshots(self, request, pk=None):
        doc = self.get_object()
        snapshots = doc.snapshots.all()
        return Response({"snapshots": SnapshotMetaSerializer(snapshots, many=True).data})

    @action(detail=True, methods=["get"], url_path=r"snapshots/(?P<snapshot_id>[^/.]+)")
    def get_snapshot(self, request, pk=None, snapshot_id=None):
        doc = self.get_object()
        try:
            snap = doc.snapshots.get(id=snapshot_id)
        except DocumentSnapshot.DoesNotExist:
            return Response({"error": "Snapshot não encontrado"}, status=status.HTTP_404_NOT_FOUND)
        return Response(SnapshotDetailSerializer(snap).data)
