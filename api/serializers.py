from rest_framework import serializers
from .models import Document, Block, DocumentSnapshot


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
    content = serializers.DictField(required=False, allow_null=True, default=None)

    class Meta:
        model = Document
        fields = ["title", "content"]


class DocumentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["title"]


class SnapshotMetaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentSnapshot
        fields = ["id", "document_id", "created_at"]


class SnapshotDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentSnapshot
        fields = ["id", "document_id", "data", "created_at"]
