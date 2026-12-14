# Sol owns the Neon workflow

The user wants to copy one prompt, upload only the files Sol identifies, and hand the raw reply back to Sol. Prepare and operate the workflow for them.

Use the current manifest, approvals, checkpoints, and Neon exports to choose the next unfinished passage in reading order. Start with one real passage and make it immediately usable. Give the user one copy-ready prompt and direct links to the small upload files. Prefer one short UTF-8 passage file with target IDs and a few relevant earlier lines. Keep the full chapter and queue local. When wider context matters, select a short earlier excerpt and identify its source.

Create and link a single inbox for raw replies. Accept a pasted chat reply or a plain text file with any name. Sol associates the reply with the issued passage using its returned IDs, strips ordinary chat formatting, validates coverage and citations, detects duplicates, and preserves partial progress. Sol handles JSONL, ordering, filenames, assembly, local dictionary glosses, review and publication. Keep the current prompt and upload file available until the reply is safely recorded. When a reply is incomplete, request only the missing or invalid lines.

After a reply arrives, process it and provide the next prompt and attachment directly. Report when a chapter becomes readable with notes. Continue authorized extraction independently while awaiting replies, following the shared production ownership rules.
