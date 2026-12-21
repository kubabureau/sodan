# Sodan

Sodan is a plugin for Claude Code. It brings a way of working with an agent: rules every session follows, a journal of the decisions you take, review panels for hard texts and decisions, and a first-day interview so the agent knows who it works with. Its memory is your own knowledge bases: folders of markdown notes connected to [kbdd](https://github.com/kubabureau/kbdd).

## What it does in a session

- **Reads before it advises.** Before it advises on a plan, a process or a decision, the session searches your bases and names the notes it found.
- **Records each decision at your "yes".** A decision goes into the session's decision file the moment you accept it, with its reason and the options you rejected, so a long conversation that gets compacted loses nothing.
- **Wraps up.** `/sodan:wrap-up` shows the recorded decisions, adds what the conversation shows was missed, lets you edit the list, and writes the accepted ones as notes in the bases they belong to: through a pull request in a base with a remote, in one commit in a base without one.
- **Shows the journal.** `/sodan:journal` lists the decisions of all your bases, newest first, and the ones still waiting to be written. A session starts with the decisions of the last 7 days of its folder's bases.
- **Convenes a panel.** `/sodan:panel` runs several critics on one text, plan or decision, each with its own source and mandate, and a judge who sorts their findings by what they stand on. You decide each finding.
- **Interviews you on the first day.** `/sodan:interview` asks short questions, one at a time, and fills the profile of your base; each note is shown first and written only at your "yes".

Nothing is written to a base without your "yes".

## Install

Setup is written for macOS. Sodan needs Claude Code 2.1.271 or later. In Claude Code:

```text
/plugin marketplace add kubabureau/claude-plugins
/plugin install sodan@kubabureau
/sodan:setup
```

`/sodan:setup` shows in plain words what it would change on the computer, asks where and in which language to make your own base, and changes the machine only at your "yes". It installs kbdd (npm package [`@kubabureau/kbdd`](https://www.npmjs.com/package/@kubabureau/kbdd)) at the version Sodan pins, and a Node for it when the machine has none fit; connects Sodan's own base read-only; makes your base; and adds a short block to `~/.claude/CLAUDE.md`. Then restart Claude Code and run `/sodan:interview`.

[plugin/README.md](plugin/README.md) tells what each part of the plugin does and what it costs in context.

## Working on Sodan

[CONTRIBUTING.md](CONTRIBUTING.md) tells how to run the tests and make a release. [docs/architecture.md](docs/architecture.md) describes how the plugin is built, and [CONTEXT.md](CONTEXT.md) is the glossary.

## License

[MIT](LICENSE).
