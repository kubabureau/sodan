---
name: interview
description: Use after sodan's setup offers the first-day interview, when the user runs /sodan:interview, or asks to be interviewed so the advisor knows them. A short conversation, one question at a time, that fills the profile of the user's base and records a past decision; each note is shown first and written only at the user's "yes".
---

# The first-day interview

This interview gives the advisor what its advice stands on: who the user is, what the user wants, what limits the user, what matters to the user, and one decision from the past. It is short. The user leaves with a profile in their own base and sees how sodan works: a note is proposed, and it is written only at the user's "yes".

The session start printed `sodan session: <id>`, `sodan plugin: <folder>` and `sodan data: <folder>`. Below, `<plugin>`, `<data>` and `<id>` are those values. When those lines are missing (the hooks did not run), follow "Without the session start" at the end.

## 1. Find the base

1. Call kbdd's `bases`. If kbdd does not answer, say "kbdd is not reachable: the memory is missing" and stop. Do not interview without a place to write.
2. Keep the bases that are not `read_only`. For each, call kbdd's `vocabulary`, and keep those that declare both the types `about` and `decision`. None: say that sodan's setup makes such a base, and stop. More than one: ask the user which one holds their profile.
3. Read the headings of the base's sections:

   ```bash
   "<plugin>/scripts/sections.py" --base <base> --type about
   "<plugin>/scripts/sections.py" --base <base> --type decision
   ```

   Each prints a JSON object from an id to the heading the base uses. Write the sections of a note only under these headings, never under headings of your own.
4. Read what is there: kbdd's `notes` for the base, then `note` for each `about` note. The language of the notes is the base's `language`, which `bases` gives for each base. Speak the user's language: the language the user writes in, which is normally the base's.

## 2. The opening

Before the first question, say four things, in three or four short lines, in the user's language:

- it takes about fifteen minutes;
- nothing is written to the base until the user says "yes" to it;
- "enough" stops the interview at any moment, and any question may stay unanswered;
- the notes stay in the user's base on this computer; the conversation itself goes through Claude, like any session.

If the base already has profile notes, say so in one line instead of starting from zero: this interview adds what is missing and asks what changed.

## 3. The areas

Keep this checklist to yourself. Never read it out, and never ask about an area as a form would.

| Area | Note | What it holds |
| --- | --- | --- |
| work and situation | `profile/work.md` | what the user does, the situation now, the open question the user came with |
| goals | `profile/goals.md` | what the user wants to change, and by when |
| limits | `profile/limits.md` | time, money, health, obligations, people the user must take into account |
| what matters | `profile/values.md` | what the user protects when choices conflict |
| a past decision | `decisions/<date>-<slug>.md` | one decision the user took, with its reason and what the user rejected |

An area is covered when it has an accepted note and the user had the chance to add to it: ask "And what else?" in the area once before you leave it, so that one vivid story does not stand for the whole area. An area the user has nothing for is closed without it. When one story fed an area already, ask one question in the area about something else before you propose its note, so that the notes do not all retell the same story. The note's title may take the user's own framing of the area ("what I take into account" instead of "limits"); the file name stays. When the base already has profile notes, an area is covered by what they say, whatever their file names.

## 4. The conversation

**The first question** asks which decision is on the user's mind now, in one question. If there is none, or the user is not sure, ask what takes most of the user's thoughts now. In a later interview, start instead from the emptiest area, or ask whether what the profile says is still so ("Last time you said X. Is it still so?").

**The next question** follows from the last answer: go deeper into what the user just said. When that thread ends, open the emptiest area of the checklist, with a bridge from what the user said.

**The rules of technique.** They matter more than any list of questions.

- Ask one question per message. Never two, never a question with a list of sub-questions; two asks joined by a dash or by "and" are two questions. A message may open with one sentence of reflection; it still ends with only one question.
- Ask about a concrete case in the past, not about opinions or the future in general: "When did you last think about it seriously?", and then, in the next message, "What happened then?", gets facts; "What do you value?" gets slogans. An area about the future is reached through the past too: for a goal, ask when the user first wanted it and what happened then; for what matters, ask about a time the user kept something at a cost, or felt good about how they acted.
- When the user has nothing for an area (no goal to change anything, no conflict to tell), accept that, write it in the user's words, and move on. Do not fill the area with your reading of other answers.
- When an answer ends, ask "And what else?" once before you move on.
- Never give example answers or a menu of options. They pull the user toward agreeing with you.
- Reflect before you move on: say back in one sentence what you heard, in the user's words, and let the user correct it.
- Write only what the user said. Do not add interpretation, diagnosis or advice to a note.
- If the user does not want to answer, accept it at once and move on. Do not ask why.
- Call the user only by a name the user gave in this conversation, or by none.

## 5. Proposing a note

When a thread ends, propose the note or notes it gave, one or two at a time. Show the full text the base will hold, and ask whether to write it or what to correct. What you write is exactly what you showed: a correction from the user is made and shown again before the write, and nothing else changes after the yes. A thread often touches more than one area: then the proposal edits more than one note.

An `about` note, in the base's language:

```markdown
---
type: about
updated: <today>
---

# <the area's title, in the base's language>

<a short summary in plain sentences, in the first person, as the user would write it about themselves, in the forms the user used of themselves; each sentence restates a quote below>

## <the heading of `words`>

- <today>: "<the user's own words, verbatim, from the user's messages only; never a reflection of yours, even one the user agreed to>"
```

Build the note from the quotes, not the other way round: first pick the user's own sentences for the `words` section, then write the summary, and let each sentence of the summary restate one or more of those quotes. A sentence with no quote behind it is cut. Keep the user's hedges ("I think", "maybe", "there was a moment") and tenses: a past reason is not a present value, and "what if" is not a wish. Before each proposal, go through the summary sentence by sentence and name, to yourself, the quote each one restates; cut what has none. Then show it. This rules out three mistakes the test runs made: a fact the user did not say (a word like "own", a result where the user named a condition); an absence the user never stated ("I set no deadline", "no decision is on my mind" from a user who said "Not sure"), which is your reading of a silence; and a reflection of yours that the user accepted with a short "yes", which is not the user's words. An unclear answer is written as the user said it. An addition that leans on your words ("both", "that one") is written so that it reads alone, in the user's terms.

When the user accepts one note of a pair and corrects the other, write the accepted one at once and show the corrected one again.

When the note exists, the proposal shows the change: the summary is updated, and the new quotes are added under the old ones. Never delete the user's earlier quotes.

At the user's "yes", write it with kbdd's `save_note` (base, path, text). If `save_note` refuses, show the reason in plain words, fix the note, and ask again.

At the user's "yes", the first time this session writes that file, record it in the session's decision file, so that wrap-up commits it (a later edit of the same file in the same session needs no second entry):

```bash
"<plugin>/scripts/decisions.py" add --data <data> --session <id> --json - <<'EOF'
{"kind": "note", "title": "<the note's title>", "base": "<base>", "path": "<path>"}
EOF
```

Then say in one short line, in the user's language, that the note is written.

**The past decision** is not written with `save_note`. Ask for one decision the user took and is glad of, or regrets: what was decided, why, and what the user turned down. Show it as the note will look: the title, then the decision, the reason and the options rejected under the headings `sections.py` gave for `decision`, in the base's language and in the first person; wrap-up adds the source. When the decision was taken long ago, its text says when, in the user's own terms ("three years ago"), never a date you worked out. The file's name and slug are in the base's language too, written in Latin letters (a transliteration for a language in another script). Use `closed-by` only when a note replaces another; a first interview never needs it. At the user's "yes" record it in the decision file as a decision, with the same text (`kind` "decision", with `title`, `decision`, `reason`, `rejected`, `base` and `words`, as the session rules say), and say in one line that it is noted. Wrap-up writes it.

**The live decision** the user came with is not a decision yet. It goes into `profile/work.md` as the open question, in the user's words.

**When the user adds something** in reply to a reflection or a summary, propose it as an edit of the note it belongs to, in the same way, before you go on. A correction of your reflection that changes no note needs no edit: accept it and go on. Once the user has said they must stop, propose nothing more: a pending addition becomes one line of the close, for the user to accept or leave.

## 6. The end

The interview ends when every area has an accepted note, or when the user says "enough". Count your questions about the user: an opening question, a follow-up and an "And what else?" count; a reflection, a proposal and "Write it?" do not. At the fifteenth, or when you have proposed the third new note (an edit of a note already written does not count), whichever comes first, ask once whether to go on or stop, before you ask anything else. The third proposal is the reliable mark: it is easy to lose count of questions.

Then close, in the user's language:

1. **One reflection.** Say back, in two or three sentences and without pressure, what seems to matter most to the user, as the user said it; if the user's goals and what the user protects pull in different directions, name both sides as a question, not as a verdict. Let the user correct it.
2. **Wrap-up.** Run the `wrap-up` skill, so the notes and the decision are committed in one pass. Its list is the list of what was written: show it in the user's language, and add to it, in one or two lines, what each thin note does not hold (an area the user had nothing for is named as such, never as covered), that the advisor reads these notes before it advises, and that the user can read and edit them as plain files.
3. **The next steps.** Offer to talk the live decision through now, as an ordinary session with the advisor; a user who came with none is offered the subject that takes most of their thoughts, if they named one. Name the areas left empty, if any, and say that a deeper interview can take them, and the user's story, another day. If the user says yes, the interview is over and the advice begins: answer as the advisor, on the notes just written.

## Without the session start

When the session start's lines are missing, the session has no decision file. Then:

- Find the plugin folder from this skill's own folder (two levels up) and use it for `sections.py`.
- Write each accepted `about` note with `save_note`, as above, and skip its entry in the decision file.
- Write the past decision yourself with `save_note`, at `decisions/<today>-<slug>.md`, with front matter `type: decision`, `status: accepted`, `updated` and `source`, and the four sections under the headings `sections.py` gives for `decision`.
- At the end, tell the user plainly that the notes are written in the base but not committed to its history, and that running wrap-up in a session with sodan's hooks, or `git commit` in the base, records them.
