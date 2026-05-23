# AppFlowy Document Schema — Critical_notes Web Format

> Fonte de verdade: `frontend/rust-lib/flowy-document/src/entities.rs`  
> Exemplos reais: `frontend/rust-lib/flowy-document/tests/assets/json/`

## Visão Geral

O formato de documento usa **dois modos** compatíveis entre si:

| Modo | Uso | Descrição |
|------|-----|-----------|
| **Tree** | Import/Export, API `GET /documents/{id}` | Estrutura aninhada, legível por humanos |
| **Flat** | Armazenamento interno, operações de bloco | Mapa plano de blocos + mapa de filhos |

---

## 1. Formato Tree (Canônico para integração web)

Usado nos arquivos de teste `tests/assets/json/*.json`. É o formato que a API REST expõe e que o editor React consume.

```json
{
  "type": "page",
  "data": {},
  "children": [
    {
      "type": "heading",
      "data": {
        "level": 1,
        "delta": [{ "insert": "Título do documento" }]
      }
    },
    {
      "type": "paragraph",
      "data": {
        "delta": [
          { "insert": "Texto " },
          { "insert": "negrito", "attributes": { "bold": true } },
          { "insert": " e " },
          { "insert": "itálico", "attributes": { "italic": true } }
        ]
      },
      "children": []
    }
  ]
}
```

### Campos raiz (nó `page`)

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|------------|-----------|
| `type` | `"page"` | sim | Sempre `"page"` na raiz |
| `data` | object | sim | Geralmente `{}` para a página raiz |
| `children` | array de Block | sim | Blocos filhos |

---

## 2. Tipos de Bloco

### `paragraph`
```json
{
  "type": "paragraph",
  "data": {
    "delta": [{ "insert": "Texto aqui" }]
  },
  "children": []
}
```

### `heading`
```json
{
  "type": "heading",
  "data": {
    "level": 1,
    "delta": [{ "insert": "Título H1" }]
  }
}
```
`level`: `1`, `2` ou `3`

### `bulleted_list`
```json
{
  "type": "bulleted_list",
  "data": {
    "delta": [{ "insert": "Item de lista" }]
  },
  "children": []
}
```

### `numbered_list`
```json
{
  "type": "numbered_list",
  "data": {
    "delta": [{ "insert": "Primeiro item" }]
  },
  "children": []
}
```

### `todo_list`
```json
{
  "type": "todo_list",
  "data": {
    "checked": false,
    "delta": [{ "insert": "Tarefa a fazer" }]
  },
  "children": []
}
```
`checked`: `true` (concluído) | `false` (pendente)

### `toggle_list`
```json
{
  "type": "toggle_list",
  "data": {
    "delta": [{ "insert": "Clique para expandir" }]
  },
  "children": [
    { "type": "paragraph", "data": { "delta": [{ "insert": "Conteúdo oculto" }] } }
  ]
}
```

### `quote`
```json
{
  "type": "quote",
  "data": {
    "delta": [{ "insert": "Uma citação importante" }]
  }
}
```

### `callout`
```json
{
  "type": "callout",
  "data": {
    "icon": "🥰",
    "delta": [{ "insert": "Mensagem de destaque" }]
  }
}
```
`icon`: emoji (string UTF-8)

### `code`
```json
{
  "type": "code",
  "data": {
    "language": "rust",
    "delta": [{ "insert": "fn main() {\n    println!(\"Hello!\");\n}" }]
  }
}
```
`language`: `rust`, `python`, `javascript`, `typescript`, `go`, `java`, `c`, `cpp`, `html`, `css`, `sql`, `bash`, `json`, `yaml`, `markdown` etc.

### `image`
```json
{
  "type": "image",
  "data": {
    "url": "https://example.com/image.png",
    "width": 272,
    "height": 92,
    "align": "center"
  }
}
```
`align`: `"left"` | `"center"` | `"right"`

### `math_equation`
```json
{
  "type": "math_equation",
  "data": {
    "formula": "E = MC^2"
  }
}
```

### `divider`
```json
{
  "type": "divider"
}
```
Sem `data` ou `children`.

---

## 3. Formato Delta (texto rico)

O conteúdo de texto segue o formato Quill Delta (compatível com formato Quill.js).

### Estrutura de um Delta
```json
[
  { "insert": "texto" },
  { "insert": "negrito", "attributes": { "bold": true } },
  { "insert": "\n" }
]
```

### Atributos de formatação de texto

| Atributo | Tipo | Exemplo |
|----------|------|---------|
| `bold` | boolean | `true` |
| `italic` | boolean | `true` |
| `underline` | boolean | `true` |
| `strikethrough` | boolean | `true` |
| `code` | boolean | `true` |
| `href` | string | `"https://example.com"` |
| `font_color` | string | `"rgb(0,0,0)"` ou `"0xff8427e0"` |
| `bg_color` | string | `"0x4dffeb3b"` |
| `formula` | boolean | `true` (inline math: `$...$`) |

### Exemplo completo com múltiplos atributos
```json
[
  { "insert": "Texto normal" },
  { "insert": " ", "attributes": {} },
  { "insert": "negrito", "attributes": { "bold": true } },
  { "insert": " e ", "attributes": {} },
  { "insert": "itálico", "attributes": { "italic": true } },
  { "insert": " e " },
  { "insert": "link", "attributes": { "href": "https://example.com" } },
  { "insert": " e " },
  { "insert": "colorido", "attributes": { "font_color": "0xff8427e0" } }
]
```

---

## 4. Formato Flat (armazenamento interno)

Usado internamente pela API para operações de bloco granulares.

```json
{
  "page_id": "550e8400-e29b-41d4-a716-446655440000",
  "blocks": {
    "block-page-id": {
      "id": "block-page-id",
      "ty": "page",
      "data": "{}",
      "parent_id": "",
      "children_id": "children-page-id"
    },
    "block-heading-id": {
      "id": "block-heading-id",
      "ty": "heading",
      "data": "{\"level\":1}",
      "parent_id": "block-page-id",
      "children_id": "children-heading-id",
      "external_id": "text-heading-id",
      "external_type": "text"
    }
  },
  "meta": {
    "children_map": {
      "children-page-id": ["block-heading-id"],
      "children-heading-id": []
    },
    "text_map": {
      "text-heading-id": "[{\"insert\":\"Título H1\"}]"
    }
  }
}
```

### Campos do bloco (formato flat)

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | string (UUID) | Identificador único do bloco |
| `ty` | string | Tipo do bloco (`paragraph`, `heading`, etc.) |
| `data` | string (JSON) | Dados do bloco serializados como string JSON |
| `parent_id` | string | ID do bloco pai |
| `children_id` | string | Chave para `meta.children_map` |
| `external_id` | string? | Chave para `meta.text_map` (somente blocos de texto) |
| `external_type` | string? | Sempre `"text"` quando `external_id` está presente |

---

## 5. Regras de conversão Tree ↔ Flat

### Tree → Flat
1. Cada nó da árvore vira um `Block` no mapa `blocks`
2. `children` vira uma entrada em `meta.children_map`
3. `delta` em `data` vira uma entrada em `meta.text_map` via `external_id`
4. `data` do bloco (sem `delta`) é serializado como JSON string

### Flat → Tree
1. Começar pelo bloco com `id === page_id`
2. Para cada bloco, recuperar filhos via `meta.children_map[children_id]`
3. Reconstruir `delta` de `meta.text_map[external_id]`
4. Montar recursivamente

---

## 6. Tabela resumo: tipos de bloco e campos `data`

| Tipo | Campos em `data` | Suporta `children` |
|------|-----------------|-------------------|
| `page` | — | sim |
| `paragraph` | `delta` | sim |
| `heading` | `delta`, `level` (1-3) | não |
| `bulleted_list` | `delta` | sim |
| `numbered_list` | `delta` | sim |
| `todo_list` | `delta`, `checked` (bool) | sim |
| `toggle_list` | `delta` | sim |
| `quote` | `delta` | não |
| `callout` | `delta`, `icon` (emoji) | não |
| `code` | `delta`, `language` (string) | não |
| `image` | `url`, `width`, `height`, `align` | não |
| `math_equation` | `formula` (string) | não |
| `divider` | — | não |
