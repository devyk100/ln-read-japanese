# Annotation packet schema 1

Start from manifest.json and keep its order. Each packet covers a verified slice. A packet includes Japanese source, 1-based PDF pages, paragraph block numbers, writing mode, printed ruby as code-point ranges, and tokenizer candidates. Candidates supply dictionary forms, readings, parts of speech and inflection labels. A candidate marked "*" is unavailable. Treat candidates as suggestions. The authored name readings in Bookworm 01 are 本須 もとす, 麗乃 うらの and 修 しゅう. Use previously introduced readings for later unmarked occurrences. Within a packet use only source up to and including your target when writing the note.

Write one result per packet at annotations/<id>.v<version>.json. Match all four metadata values exactly. Provide one sentence record per source sentence in source order, and one word record per token bearing an ID, in token order. Blank or punctuation tokens without an ID need no record. Use a short contextual English gloss, a natural English sentence translation, and a brief Japanese-focused explanation in English. Optional fields may be omitted. Supply reading overrides in kana where relevant, and keep author ruby as its own source field. Only add grounded kanji facts. Expressions use the subset of token IDs in source order and can cover discontiguous grammar. citations is an array of earlier sentence IDs in this packet. Earlier source text is already in the packet.

## Worked example with invented source

Suppose demo.s001 is 母に「休みなさい」と言われた。 and demo.s002 is 先生にまで言われた。 The following illustrative sentence record assumes the source has five lookup IDs.

```json
{
  "id": "demo.s002",
  "translation": "Even my teacher told me to rest.",
  "explanation": "に marks who gave the advice in this passive. まで adds the teacher as a surprising further person. The earlier line supplies what they said.",
  "citations": ["demo.s001"],
  "words": [
    {"id": "demo.s002.w01", "gloss": "teacher", "reading": "せんせい"},
    {"id": "demo.s002.w02", "gloss": "marks who said it"},
    {"id": "demo.s002.w03", "gloss": "even"},
    {"id": "demo.s002.w04", "gloss": "be told"},
    {"id": "demo.s002.w05", "gloss": "past passive ending", "inflection": "Passive of 言う, past tense"}
  ],
  "expressions": [
    {"words": ["demo.s002.w02", "demo.s002.w03"], "explanation": "に gives the source of the action. まで means even this person."}
  ]
}
```

The top-level object for a result is {"id": "...", "version": 1, "schema": 1, "sha256": "...", "sentences": [...]}. Verify the temporary result before renaming it into the published location.

```powershell
python reader/validate.py reader/packets/bookworm-01-prologue.v1.json annotations/bookworm-01-prologue.v1.tmp.json
```
