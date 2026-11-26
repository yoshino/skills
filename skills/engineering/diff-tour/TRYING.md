# Trying it

The 「動かして確かめる」 section tells the reader how to see each new behaviour working on their own machine, with a screenshot of it running at HEAD. It sits near the top: the reader feels what changed before reading how. Checking that it works by running it is the reader's QA; a screenshot is the strongest evidence that it does (see `CREDITS.md`).

## What can be touched

Something a person reaches from outside the code: a screen or a change to one, a command or script the repository ships, an HTTP endpoint another client calls, a job someone starts by hand. A refactor, code with no entry point, tests, docs and config alone are not. When nothing in the diff can be touched, delete the section and take no screenshots.

## The steps

Write them from the code at HEAD, for the reader's own checkout.

- **Start.** `git switch <branch>`, then the repository's own commands as its README or CLAUDE.md writes them. Below them, the URL to open and the user to log in as, from the seeds.
- **One `.try` per thing to touch,** in chapter order, its heading linking to its chapter (`<a class="owner" href="#ch-…">→ 章 N</a>`).
- **Each step is what the reader does,** in the screen's own words: the menu or path, the button's label as the views or locale files write it. When a step needs data that is not there after setup (a Finding, a failed check), say how to make it, with the seeds or a script the repository ships.
- **`.expect`** says what the reader sees when it works, in a sentence or two.

## Screenshots

Take one for every `.try` that is a screen; a command or an endpoint gets steps only. A screenshot shows HEAD running in a copy on this machine, never the reader's checkout.

1. **Plan the run.** Read how the repository starts: README, CLAUDE.md, `bin/setup`, `bin/dev`, `Procfile.dev`, `compose.yaml`, the database config. Plan it to touch nothing the reader uses:
   - **Code**: `mkdir <work>/app && git -C <repo> archive <head> | tar -x -C <work>/app`. Copy an untracked file the app cannot start without (`.env`, a key) from the checkout only when needed, and name it when you ask.
   - **Database**: one of its own, named `<app>_diff_tour`, set through the app's own setting (`DATABASE_URL`, `DB_NAME`, …) and made by the app's own setup in the copy. Never the development or test database.
   - **Port**: a free one of its own, such as 3900 (check with `lsof -i :3900`).
   - **Services**: a server that is already running, such as a database container, is used only through the new database. Start a service only when none runs, and stop it afterwards.
   - **Nothing sent outside**: when the app's development settings would really deliver mail or call a webhook, don't press what sends.
2. **Ask first.** Before running anything, show the user every command in order: copy, setup, start, data, stop, clean up. Say what each one writes: directories, database, containers, port. Run nothing until they say yes. On a no, write the steps without screenshots.
3. **Start** the app in the background, its log in `<work>/app.log`, and wait until the port answers. When it does not start, read the log and fix the plan once; ask again if the fix changes what the run writes. When it still fails, tell the user why and go on without screenshots.
4. **Make the data** the screens need, the way the steps tell the reader to, or by clicking through the screens in the plan itself.
5. **Shoot.** Write a plan per session (below) and run:

   ```sh
   python3 -I <skill>/scripts/diff_tour.py shoot <work>/plan-<name>.json <work>/shots
   ```

   On an error it names the step and saves `failed.png`, the page where it stopped. Look at it, then fix the plan.
6. **Look** at every screenshot. One that does not show what its `.expect` says is a finding: retake it, or, when HEAD really behaves differently, write what it does. Never caption around it.
7. **Clean up**: stop the app, drop its database, stop what you started, delete `<work>/app`. Done when every cleanup command succeeded; tell the user about any that failed.

## The plan

```json
{
  "url": "http://localhost:3900",
  "steps": [
    {"go": "/login"},
    {"fill": "#email", "with": "admin@example.com"},
    {"fill": "#password", "with": "password"},
    {"click": "button", "text": "ログイン"},
    {"wait": "h1", "text": "Reference App"},
    {"go": "/projects/1/waivers"},
    {"shot": "waivers.png", "of": "main"}
  ]
}
```

- `url` is the app on this machine (`localhost` or `127.0.0.1`); `go` takes a path on it.
- `fill` sets the field a CSS selector names, the way typing would; a select takes an option's value or its label.
- `click` presses the element; with `text`, the first one holding that text. Every `confirm()` is accepted.
- `wait` waits until an element exists, holding `text` when given. After a click that changes the page, wait for something only the new page has.
- `shot` saves a PNG. With `of` it shoots that element and a 12px margin; without it, the window; with `"full": true`, the whole page up to 4000px. Shoot the part that changed (the form, the table, the panel) rather than the whole screen; a whole screen only when its layout is the point.
- Optional: `width` and `height` of the window (1280 × 900), and `timeout`, seconds per step (15).
- One plan is one browser with a fresh profile: log in at its start.

## Placing

```html
<figure class="shot"><dt-shot src="shots/waivers.png" alt="Reference App の Waiver の一覧。効いているものに「撤回する」がある"></dt-shot></figure>
```

`src` is relative to the draft. build embeds the PNG in the page, 3 MB at most each, and fails on a missing file or one that is not a PNG. `alt` says what the shot shows. The frame labels it as taken from HEAD, so it never passes for a sketch. A narrow shot sits beside its steps; a wide one wraps below them.
