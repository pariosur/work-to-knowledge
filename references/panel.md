# Learning panel

An optional local web page that shows the store. It has three views. Today has a short daily quiz and the tasks in progress and done, grouped by day. The map has the stages across the top and two views. Matrix, the default, lists topics under their product area with each topic's task count on one scale, and shows the patterns as columns: a column's bar counts the tasks that used the pattern, and a dot marks each topic whose tasks used it. Only patterns used in two or more topics get a column until you filter. Network places each topic near its area and joins it to the two topics whose patterns overlap most with its own. Hovering or clicking anything lights what it touches. A narrow window shows the map as a column instead. The trail shows one task: why it exists, what was learned, each decision with its concept, and the debrief. ⌘K (Ctrl+K elsewhere), or the search button, finds patterns by name or definition and tasks by name, and the matrix's pattern filter narrows its columns as you type. The panel only reads the store. It never writes notes or changes the recording rules in [workflow](workflow.md).

Start it only when the user asks. It is a long-running process, so it is not part of the recording loop.

```sh
python3 scripts/panel.py CONFIG [--port 8765]
```

Open `http://127.0.0.1:8765/`. It needs Python 3 and nothing else. It listens on 127.0.0.1 only and has no login, so never expose it on another interface.

## On a remote machine

Run the panel on the machine that holds the store, inside tmux or another session that survives a disconnect. Then forward the port from the laptop and open the same address there:

```sh
ssh -N -L 8765:localhost:8765 HOST
```

`localhost` and `127.0.0.1` both work as the address in the laptop's browser. Posts from any other address are refused.

## What it reads

Everything comes from the store named in CONFIG. A missing folder shows as empty.

- `journals/*.md`: one task each. The panel uses the title, `Task ID`, `Status` (anything other than done, closed, complete, completed, abandoned or cancelled counts as in progress), and three optional lines. `Topic:` places the task on the map, `Summary:` is one line on what the task does, shown under an in-progress task on Today, and `Why:` is the reason the task exists. Events typed `decision` or `key decision` become the trail's decisions. A link into `concepts/` inside a decision names its concept. Events typed `learned` are facts learned about the domain, with the source after a final `|`. Events typed `concept` link a concept that the task used without tying it to one decision, such as a debrief's list of concepts; the map and the pattern card count them with the decisions' concepts. The date of the last event decides which day a task appears under.
- `debriefs/*.md`: matched to a journal by the link on its `Journal:` line.
- `concepts/*.md`: the first sentence of the definition shows beside each decision that links the concept, and feeds the quiz's concept questions.
- `cases/*.json`: optional practice cases for the daily quiz, described in [templates](../assets/templates.md).

## Optional settings

All settings live under `panel` in the config. Leave out the section to use the defaults.

```json
"panel": {
  "taxonomy": null,
  "usage_log": null,
  "ask": {"enabled": false, "model": "sonnet", "repos": []}
}
```

- `taxonomy`: a JSON file with `P` (topics: `{"key": {"k": "Label", "t": "why it matters", "a": "area-key"}}`), and optionally `A` (areas: `{"k", "t", "s": [stage keys]}`) and `S` (stages: `{"k", "t", "chain": true}`). Without it each `Topic:` value is its own label and the map has no areas or stages.
- `usage_log`: a file path. When set, the panel appends what the reader opens and answers there, plus each question and answer from the ask box. Off by default.
- `ask`: a chat box that runs a read-only Claude Code conversation over the store and the listed repositories. Each question is a paid model call. It needs `claude` on the PATH; without it the box stays hidden. The conversation can read files and run `git show`, `grep`, `log` and `diff` in the listed repositories, and nothing else. The first question of a day starts a new conversation.

Relative paths resolve against the config file's folder.
