import uuid
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

BLOCK_TYPES = [
    ("page", "Page"),
    ("paragraph", "Paragraph"),
    ("heading", "Heading"),
    ("bulleted_list", "Bulleted List"),
    ("numbered_list", "Numbered List"),
    ("todo_list", "Todo List"),
    ("toggle_list", "Toggle List"),
    ("quote", "Quote"),
    ("callout", "Callout"),
    ("code", "Code"),
    ("image", "Image"),
    ("math_equation", "Math Equation"),
    ("divider", "Divider"),
]


class Document(models.Model):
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
    # ID como string para compatibilidade com o formato AppFlowy
    id = models.CharField(primary_key=True, max_length=36)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="blocks")
    ty = models.CharField(max_length=50, choices=BLOCK_TYPES)
    data = models.JSONField(default=dict)
    parent_id = models.CharField(max_length=36, blank=True, default="")
    children_id = models.CharField(max_length=36, blank=True, default="")
    external_id = models.CharField(max_length=36, blank=True, null=True)
    external_type = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["document", "parent_id"]),
        ]

    def __str__(self):
        return f"Block {self.ty} ({self.id[:8]})"


class ChildrenOrder(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="children_orders")
    ordered_block_ids = models.JSONField(default=list)

    def __str__(self):
        return f"ChildrenOrder {self.id[:8]} ({len(self.ordered_block_ids)} filhos)"


class ExternalText(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="external_texts")
    delta = models.JSONField(default=list)

    def __str__(self):
        return f"ExternalText {self.id[:8]}"


class DocumentSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="snapshots")
    data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Snapshot {self.document_id} @ {self.created_at}"
