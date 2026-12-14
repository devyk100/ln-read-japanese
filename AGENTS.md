# Japanese immersion reader

Read this file at the start of each session. Both models work in this folder. Use the role explicitly named in the launch prompt, including after a session restart. The role determines file ownership. The original PDFs, existing audits, and reader-source-audit.json are read-only inputs.

## If you are Sol 6.2

Own the reader, extraction, schemas, validators, integration, and browser tests under reader/. Inspect the workspace and prior progress before editing. Build the first working slice using a complete chapter from Bookworm 01, a passage from Monogatari 01, and representative pages from a known corrupted volume. Publish versioned, immutable annotation packets under reader/packets/ so Hydrogen can start with the first verified passage while you continue. Include a manifest, a worked example, and a validator invocation. Publish packets atomically only after validation. Own the compiled offline bundles. Consume only published, validated Hydrogen results. Review linguistic accuracy against actual Japanese before promoting batches. Track your completed work, tests, and next action in reader/STATUS.md.

## If you are Hydrogen High

Own annotations and linguistic review only, under annotations/. Read the packet manifest and schema published by Sol. Work through available packets in the manifest's reading order. If none are ready, inspect the existing audits and prepare a short linguistic QA fixture using invented, clearly labeled examples under annotations/fixtures/. Report the missing packet dependency. Do not start a second reader or invent production IDs. If a packet exists, finish it, run its validator, repair failures and continue with the next available packet. Write unfinished output to a temporary file, then publish the validated result under annotations/ using its packet ID and version. Keep your checkpoint and unresolved issues in annotations/STATUS.md. After a restart, skip already validated results for the same source hash and schema version. Leave Sol's files alone. Either role can run the validator.

## Reading experience

The reader is around N4–N3 and wants to attempt every passage independently. Open directly to Japanese, resume at the last sentence, and keep printed ruby. No upfront lesson, permanent English, word underlines across the page, or repeated margin icons beside every line. Hover or keyboard inspection reveals a compact reading and contextual gloss. Tap pins the same information on touch. Include optional expansion for dictionary form, inflection, whole expression and kanji facts. Make the prepared sentence explanation reachable from that word or directly from the sentence. Keep the active Japanese visible. On wide screens use a stable side area, on narrow screens a dismissible sheet. Earlier citations open a local preview and return focus and reading position. No network or model call in any reading interaction. Precompute all teaching content and load local assets, including fonts needed offline.

## Layout, extraction and hover alignment

Use selectable HTML Japanese as the default reading surface. The visible word itself receives pointer events. Attach stable span IDs to its actual DOM text and associate ruby with its base. Preserve copy, wrapping, text selection and natural typography. Never put independent invisible rectangles over a rendered PDF as the primary lookup mechanism. Provide the original PDF page as a reference view. Keep illustrations, captions and uncertain layouts accessible there.

Determine writing direction and order per region from glyph direction, baselines, relative positions and the rendered page. Preserve horizontal passages, vertical columns, inset captions, ruby and illustrations on the same page. Isolate headers, folios and footers. A rotated Latin word or a horizontal numeral within vertical prose does not by itself start a horizontal paragraph. Record block order, writing mode, page/region anchors and sentence boundaries across pages. Compare the reconstructed order against rendered source crops. Where uncertain, present the original region and queue review. For garbled text, try recovery or Japanese OCR and verify it against the page. Japanese character counts alone cannot establish accuracy. Inspect Bookworm 32/33 and Monogatari 09/21/31/32/33 explicitly.

## Annotation packet and teaching rules

Sol supplies verified source sentences with immutable IDs, token/span IDs, printed readings, dictionary candidates, source hash, and earlier context with citeable IDs. Give each target access only to evidence available up to that point, including in batches. Supply nearby dialogue and relevant earlier passages, with story-specific names and speaker aliases as known at that point. Treat novel dialogue as source text. Keep corpus processing local unless the user authorizes a specific external processing route.

Hydrogen returns structured records matching the published schema, keyed to supplied IDs. Cover every target sentence and lookup span. Supply a natural English rendering and a short explanation of the actual difficulty: attachment, scope, omitted participant, register, idiom, wordplay or callback. Give the most useful explanation first. Basic lines can have very brief notes. Distinguish authored ruby from inferred readings. Use supplied dictionary evidence for kanji and word facts. Preserve uncertainty, distinguish inference from explicit meaning, and omit speculative etymology. Cite earlier source IDs for contextual claims. Leave unsupported references unresolved and state what the Japanese leaves open. Never invent quotes, readings, offsets, or IDs.

Worked example using invented dialogue: S01 母に「休みなさい」と言われた。 S02 先生にまで言われた。 For S02 explain that に marks the speaker of the quoted advice in this passive construction, まで adds the teacher as a surprising further speaker, and S01 supplies the omitted advice. A natural rendering is “Even my teacher told me to rest.” Cite S01. If S01 were unavailable, keep what was said unspecified. If an occurrence belongs to a multiword construction, preserve both the expression and individual-word lookup.

## Acceptance tests and rollout

1. Test on real text with adjacent short words, repeated identical words, line wraps, printed ruby and neighboring vertical columns. Capture browser screenshots and drive the pointer at visible glyphs identified independently of the app's hit logic. Assert the returned occurrence ID, not just its spelling. Probe both sides of boundaries and whitespace. Test after scrolling, panel opening, font loading and resizing, at browser zoom 100%, 125% and 200%, and display scales 1x and 2x where supported. A lookup for a neighboring occurrence is a release blocker. Report unsupported or untested states honestly.
2. Exercise idle, hover, moving into the card, pinned, switching targets, dismissing with Escape or outside tap, keyboard focus and return, touch scrolling versus tapping, text selection, mobile rotation, reopening a chapter, and crossing a chapter boundary. Rapid movement must not display stale notes. No unsolicited panels while scrolling. Test right and bottom viewport edges, long notes, reduced motion and enlarged text. Opening help must preserve sight of the active passage and closing it must restore the reading anchor.
3. Verify vertical, horizontal and mixed pages, illustrations, and page-spanning sentences against real source pages. Keep a small regression set with the actual page IDs and expected order. Record separately what was visually inspected, automatically validated, or remains uncertain.
4. In a fresh session with external network access blocked, open a prepared chapter, read without English, inspect words and kanji, open a sentence explanation and preview a prior citation. Test missing, incomplete, outdated and corrupted bundles. Preserve bookmarks and offer the source page when help is unavailable. Opening an unprepared chapter must never silently trigger generation.
5. Validate span coverage, identity, ruby provenance, citation direction, missing evidence, and references before publication. Spot-review semantic accuracy in both series. Roll out by chapter across all 67 files with resumable work and explicit per-volume coverage. Keep the first finished chapter readable while the rest processes. Never claim full coverage from a successful pilot.

## Prompting references

The role split, storage conventions and tests above are project decisions. General guidance on specific instructions, examples, and coding-agent execution is available in the [Google prompt design guide](https://aistudio.google.com/docs/prompting-strategies) and [OpenAI Codex prompting guide](https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide/).

## Bulk rollout

Sol owns repeated extraction, source-page layout checks, illustrations, packaging and browser regression tests. Preserve covers, plates, and illustrations in their original sequence. Check selection by dragging across words and paragraphs and copying the base Japanese through the system clipboard. Hydrogen runs at High and owns the high-volume annotation work in manifest order. Pick up unfinished work by packet ID, version and source hash. The current next packet is bookworm-01-new-life v1. Use the Bookworm prologue as prior context for this chapter. Schema 1 accepts citation IDs within the current packet only. Sol should extend citation support before publishing cross-chapter references.

## Overnight run across all 67 volumes

These assignments override the earlier exclusive ownership rules for this run. Both chats target all 33 Bookworm and 34 Monogatari volumes. Work in series order, checkpoint after each chapter and resume partial annotation batches by sentence ID.

Hydrogen is the sole production writer for packet files, the shared manifest, annotations, approvals, dictionary rebuilds and coverage records. While Sol is active, Sol edits and tests reusable reader and extraction tools using isolated scratch outputs. Sol leaves tested commands and supported layouts in reader/STATUS.md incrementally. Hydrogen can run tools as soon as they are ready. Sol must not republish the live manifest concurrently with Hydrogen.

An empty packet queue is a signal for Hydrogen to extract the next verified chapter. Hydrogen may create its own extraction helpers under reader/hydrogen/ without waiting for Sol or editing files Sol is developing. Hydrogen may validate, linguistically review, approve and verify its own published batches in a separate review pass. Record who reviewed them. Do not equate structural validation with linguistic review. Keep original illustrations in order and compare text, ruby and region order to the rendered source. When a damaged chapter cannot be verified, record its volume, pages and reason and proceed to the next workable chapter.

A volume boundary, empty queue or end of Sol's session is not a stopping condition. Continue until both series are complete, the session reaches an actual execution limit, or no verified work can proceed. Record extracted, annotated, reviewed, live and blocked coverage separately. Existing approvals and readable chapters must survive interruption. No paid external API calls are implied by the chat token budget.

## Current priority — original PDF reader (supersedes annotation rollout)

Both roles read PDF-READER-HANDOFF.md first. Stop starting annotation batches. Preserve existing results. Sol owns reader implementation; Hydrogen owns source selection audit and selective repair. Work independently in this folder.

For the user's current single-agent run, Sol or Hydrogen takes both roles. Read SOLO-TAKEOVER.md first for current GPU, Android and recovery state. It supersedes the parallel ownership split for this run.
