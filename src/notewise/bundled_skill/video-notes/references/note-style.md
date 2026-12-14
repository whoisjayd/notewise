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

## Structure

Transcript parts are only how the material is fetched and saved. The chapter follows the ideas.

- `finalize_note` adds the document title (`#`). Write it in no part.
- While drafting, start every part with your own heading: `##` for a new section, `###` to continue the section the previous part ended in. A part without a leading heading gets the raw part title, which is rarely a good one. The first part starts with the Overview; the last part ends with Summary and Key terms.
- Name sections for ideas ("Why search takes log n steps"), never for time or order. No chunk labels, marketing words, HTML or hand-written table of contents; exports add contents.
- A part that only repeats or barely starts an idea: fold it into the neighbouring section and save it as `<!-- covered in "Section name" -->`. It then adds nothing to the document.
- Write mathematics as TeX: `$n \log n$` inline, `$$ ... $$` on lines of its own for a displayed formula. Code blocks are for code and commands only, never for equations.
- Number footnotes within each part from `[^1]`, each defined in that part. `finalize_note` renumbers them and lists a repeated source once.

## Parts

Each part is saved alone and joined later. Do not repeat what an earlier part taught; name it. Introduce a term once, where it is first needed.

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
