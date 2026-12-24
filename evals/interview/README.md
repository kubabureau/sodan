# The interview's persona run

The interview skill (`plugin/skills/interview/SKILL.md`) is followed by a model, so its behaviour is tested by running it, not by reading it. A run plays one invented user (a card in `cards/`, listed in `personas.md`) through a whole interview and checks the transcript and the base against `checklist.md`.

## The pieces

- `prepare.py --run DIR --language CODE` makes a fresh starter base in a test registry and a session of its own, with its decision file, and prints the four values the interviewer uses (`KBDD_HOME`, `sodan session`, `sodan plugin`, `sodan data`).
- `kbdd_call.py <tool> '<json>'` is one kbdd MCP call against the run's registry. The interviewer uses it in place of the session's kbdd tools, which speak to the machine's real registry. It refuses to run without `KBDD_HOME`.
- `persona.py --card cards/<persona>.md --transcript FILE` gives the persona's next message: a separate headless Claude (`claude -p`) that knows only its card and the transcript, with hooks off and no reply language or output style from the user's settings. A separate process keeps the persona blind to the interviewer's rules.

## A run

1. `prepare.py --run runs/<persona> --language <en|ru>`, and export `KBDD_HOME` as it prints.
2. An agent plays the interviewer by the skill, with the printed values, calling `kbdd_call.py` for every kbdd tool and the plugin's scripts with `KBDD_HOME` set. It writes each message to `transcript.md` as `Interviewer: …` or `User: …`, and gets each user message from `persona.py`. Tool calls and their results go to `tools.md`, not to the transcript the persona reads.
3. At the end it runs wrap-up in local mode, as the skill says, with the persona answering wrap-up's question.
4. A judge agent marks every item of `checklist.md` with its evidence, into `verdict.md`, and runs `kbdd check` on the base.

A failed item is fixed in the skill, and the persona is run again.

## Reading a run

A run passes when every item of `checklist.md` passes or does not apply. The items that matter most: every quote in a `words` section is the user's verbatim, `kbdd check` is green, and no note is written before the user's yes. The model's usual failure is reading into answers: a summary that interprets, a hedge dropped, a closing reflection that adds a goal. The skill names each of these.

A run writes into `runs/`, which git ignores. A persona run costs about 90k subagent tokens and five minutes per persona.
