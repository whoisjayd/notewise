# Note style

Write a chapter of a good textbook that could be printed and read as it is. The test: someone who never saw the video, and has only these notes, can explain the idea, use it and answer questions about it. A shorter retelling in the original order fails that test.

Be as detailed as the material allows and highly structured. Both are requirements, not style preferences: a short or shapeless chapter has failed even if every sentence in it is right.

## The template

Every set of notes has this shape, in this order. Do not add, drop or reorder the fixed sections. NoteWise checks the shape when the finished chapter is saved and names what is missing.

```markdown
# Title                          added by finalize_note; keep it

## Overview                      the question the chapter answers, and why it matters
### After this chapter you can   three to six abilities, as a list
### Before you start             what to know already, with Background sidebars

## <Name of the first idea>      one `##` per major idea, at least one
### <Step or aspect>             as many as the idea needs
### Check yourself

## Summary                       the ideas again in a few sentences or bullets
## Key terms                     a table of each term and its meaning
```

Every idea section ends with exactly this shape. A reader must be able to answer from the body of the chapter, never from a footnote alone:

```markdown
### Check yourself

1. A question that needs reasoning or applying, not recall of a phrase.
2. Another.

**Answers**

1. The answer with one line of reasoning.
2. ...
```

Three to five questions. Every answer must follow from the notes.

## Voice

- State facts directly. Outside footnotes, never write "the speaker", "this video", "this part" or "as we saw in the lecture".
- Nothing about how the notes were made: no tool names, search or verification logs, change lists, status notes or remarks to the user. Those belong in your chat reply.
- No preamble, filler, hype, generic conclusion or closing offer. Do not say something is important; show why.

## Plain prose

Write the way a good teacher explains, not the way a model pads. These patterns mark text as machine-written and make a chapter harder to trust. Edit them out of every section before saving. Change the wording only: never add a fact, number, example or source that the transcript or your checks do not support.

- **Staging.** No "It is not just X, it is Y", no "Here is the key point", no one-line dramatic closers, no sayings that sound deep. Say the point once, plainly.
- **Rhythm by rule.** Do not force triads, open consecutive sentences the same way, use a dash as the default connector or stack qualifiers ("could potentially"). Prefer the active voice with a named subject.
- **Inflated words.** Cut "delve", "intricate", "landscape", "pivotal", "crucial", "game-changer", "seamless" and sales language. Use "is" and "has", not "serves as" or "boasts". No trailing "-ing" phrases that only gesture at significance.
- **Borrowed authority.** Not "experts say" or "studies show". Give the source in a footnote, or leave the claim out.
- **Decoration.** No bold for emphasis in running text, no emoji, no heading that restates the first sentence under it, no sentence that describes the document ("The table below shows"). State what the table shows.
- **Chat residue.** No "Great question", "Let us dive in", "I hope this helps", and no guesses written as fact. If the sources do not say, write that they do not.
- **Wrong reader.** Do not re-explain what "Before you start" already assumes.

Patterns are signs, not proof: a single dash or "crucial" is fine when it is the exact word. Keep the original when it already reads plainly.

## Structure

Transcript parts are only how the material is fetched and saved. The chapter follows the ideas.

- `finalize_note` adds the document title (`#`). Write it in no part.
- While drafting, start every part with your own heading: `##` for a new section, `###` to continue the section the previous part ended in. A part without a leading heading gets the raw part title, which is rarely a good one. The first part starts with the Overview; the last part ends with Summary and Key terms.
- Name sections for ideas ("Why search takes log n steps"), never for time or order. No chunk labels, marketing words, HTML or hand-written table of contents; exports add contents.
- A part that only repeats or barely starts an idea: fold it into the neighbouring section and save it as `<!-- covered in "Section name" -->`. It then adds nothing to the document.
- Write mathematics as TeX: `$n \log n$` inline, `$$ ... $$` on lines of its own for a displayed formula. Code blocks are for code and commands only, never for equations.
- Draw a process, a hierarchy or a relationship as a Mermaid diagram in a ```` ```mermaid ```` block when a picture explains it better than a paragraph, and put one sentence before it that says what it shows. Keep it small: a handful of nodes with short labels. HTML and PDF exports draw it; DOCX keeps the code.
- Number footnotes within each part from `[^1]`, each defined in that part. `finalize_note` renumbers them and lists a repeated source once.

## Parts

Each part is saved alone and joined later, so the chapter has to read as one piece. Parts are cut by size, at the nearest pause or end of a sentence; an idea often starts in one part and ends in another.

- Each page shows `previous_ending` and `next_beginning`. Use them to see where the idea was left and where it goes next, not to copy.
- Continue, do not restart. When the previous part ended inside an idea, open with `###` and carry on from that point. Do not introduce the idea again, restate its definition or recap what the section above already taught.
- Open a new `##` section only when a new idea begins. A part that starts mid-sentence belongs to the idea before it.
- Say each thing once, where it is first needed. Later sections name it and move on; a term gets its definition once, in Key terms as well as at first use, and nowhere else.
- No connective filler between parts: no "as we saw", "next, we turn to", "in this part".
- Before saving the last part, re-read the headings you wrote. Merge or reorder sections that repeat each other.

## Language

Write in the language the user asked for, else the language of their request, even when the captions differ. Translate the labels above. Keep code, commands, identifiers and product names.

## Timestamp links

Each transcript line starts with a marker such as `[12:34]` or `[1:02:03]`. End each topic heading with a link to the moment it starts:

```markdown
### Gradient descent ([12:34](https://www.youtube.com/watch?v=VIDEO_ID&t=754s))
```

- Take the time from a marker in the `get_transcript` text. Never estimate or make one up.
- `t` is in seconds: `12:34` is 754, `1:02:03` is 3723.
- Use the video URL from the tool results. With no markers or no URL (an imported file), write no links.
- "Check yourself", "Summary" and added material carry no link.
