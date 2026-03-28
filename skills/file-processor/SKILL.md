---
name: file-processor
description: >
  Skill for handling file uploads and document processing in Claude-powered apps.
  Use this skill when building file upload endpoints, converting documents to base64
  for the Claude API, extracting text from PDFs/DOCX/images, managing file storage,
  or implementing document-to-context pipelines. Trigger when the user asks about
  handling uploads, processing documents, or feeding files into Claude.
---

# File Processor Skill

Handles the pipeline of user-uploaded files → processed content → Claude API input.

## Supported File Types

| Type       | Media Type           | Claude Input Type | Max Size  | Processing           |
|------------|----------------------|-------------------|-----------|----------------------|
| PDF        | application/pdf      | document          | 32MB      | base64, native       |
| PNG        | image/png            | image             | 20MB      | base64, native       |
| JPEG       | image/jpeg           | image             | 20MB      | base64, native       |
| GIF        | image/gif            | image             | 20MB      | base64, native       |
| WebP       | image/webp           | image             | 20MB      | base64, native       |
| DOCX       | application/vnd...   | text extraction   | —         | Extract text first   |
| XLSX       | application/vnd...   | text extraction   | —         | Convert to CSV/JSON  |
| CSV        | text/csv             | text              | —         | Read as string       |
| TXT/MD     | text/plain           | text              | —         | Read as string       |

## Upload Endpoint Pattern

```javascript
import multer from "multer";
import { readFile } from "fs/promises";

const upload = multer({ dest: "/tmp/uploads/", limits: { fileSize: 32 * 1024 * 1024 }});

app.post("/api/upload", upload.single("file"), async (req, res) => {
  const file = req.file;
  const processor = getProcessor(file.mimetype);
  const claudeContent = await processor(file.path, file.mimetype);

  // Store reference for conversation context
  await db.query(
    "INSERT INTO file_refs (conversation_id, filename, content_block) VALUES ($1, $2, $3)",
    [req.body.conversationId, file.originalname, JSON.stringify(claudeContent)]
  );

  res.json({ status: "processed", filename: file.originalname });
});
```

## File-to-Claude Content Converters

```javascript
function getProcessor(mimeType) {
  const processors = {
    "application/pdf":  processPDF,
    "image/png":        processImage,
    "image/jpeg":       processImage,
    "image/gif":        processImage,
    "image/webp":       processImage,
    "text/plain":       processText,
    "text/csv":         processText,
    "text/markdown":    processText,
  };

  // Handle DOCX/XLSX with specific processors
  if (mimeType.includes("wordprocessingml")) return processDOCX;
  if (mimeType.includes("spreadsheetml"))    return processXLSX;

  return processors[mimeType] || processText;
}

async function processPDF(filePath) {
  const data = await readFile(filePath);
  return {
    type: "document",
    source: { type: "base64", media_type: "application/pdf", data: data.toString("base64") }
  };
}

async function processImage(filePath, mimeType) {
  const data = await readFile(filePath);
  return {
    type: "image",
    source: { type: "base64", media_type: mimeType, data: data.toString("base64") }
  };
}

async function processText(filePath) {
  const text = await readFile(filePath, "utf-8");
  return { type: "text", text };
}
```

## Injecting Files into Conversation

When a file has been uploaded, prepend its content to the next user message:

```javascript
async function buildMessageWithFiles(conversationId, userText) {
  const fileRefs = await db.query(
    "SELECT content_block FROM file_refs WHERE conversation_id = $1 AND used = false",
    [conversationId]
  );

  const content = [];

  // Add file content blocks first
  for (const ref of fileRefs) {
    content.push(JSON.parse(ref.content_block));
  }

  // Add user's text message
  content.push({ type: "text", text: userText });

  // Mark files as used
  await db.query(
    "UPDATE file_refs SET used = true WHERE conversation_id = $1",
    [conversationId]
  );

  return { role: "user", content };
}
```

## Large File Strategy

For files exceeding Claude's context window:

1. **Chunking** — Split into pages/sections, process each separately
2. **Summarize-then-query** — First call summarizes the doc, second call answers questions using the summary
3. **RAG pipeline** — Embed chunks into vector DB, retrieve relevant chunks per query
