# Voice Lab

Voice Lab is a local prototype for writing, casting and illustrating an audiobook. One person can direct, edit, illustrate and prooflisten. Start with an uncast manuscript. Keep the character, the actor, the performance and the drawing separate so you can change one without losing the others.

## Try it

Use Python 3.12 or newer on Linux and a current desktop browser. The writing desk and project files work with the Python standard library.

```sh
./voice-lab
```

This opens **Write & cast** on a temporary loopback address. Keep the terminal open and press Ctrl+C when finished. For offline use, run `./voice-lab author` and open the printed HTML path. No login, GPU or inference is needed for the offline editor.

1. Choose **Try a short scene**, paste a book or open a plain text or Markdown file. Separate speaking parts with blank lines. A ProseCraft Markdown export works as text input.
2. Give a character an initial description, appearance and delivery. Pick an actor, describe a new synthetic voice, or leave casting open.
3. Use **View at line** and add a change from that point. A visual change can happen during another character’s dialogue. A later recast can keep the earlier costume. Check the affected range. Save the book before closing. On a configured speech worker choose a line, then Generate reading to hear a catalog voice speak your own words. Save the WAV separately. For a sequel, use **New book with this cast** after saving to copy the final state of the cast into a new blank volume. Paste the next manuscript there. **Open book** loads a separate project.
4. Open **Illustrate**. Cut-paper storyboard is the default. Edit the prompt or try one of five other directions. Open a static 960 × 540 SVG. Select a part, move it and change the color of a shape. Save the illustration project to keep alternate drawings, prompts, review notes and approvals. Download SVG for a vector editor or import it into [AniCraft](https://github.com/CC-David-CC/anicraft).
5. When using a private media edition, open **Listening room** for the ensemble scene, the auditions, a blind comparison and an exact pause comparison. Export the review to keep it across browsers.

The public checkout contains the editor, original scripts, voice descriptions, recipes and tests. Recordings, illustrated examples from a specific production, model files, auditions, reviews, saved books, keys and machine settings stay with their owner. The sample story is an original classroom exercise. This repository does not grant rights to anyone’s voice.

## What works now

| Task | Scope |
| --- | --- |
| Write and cast | Local text, Markdown and portable book JSON with optional saved auditions |
| Follow character development | Passage anchors and independent description, appearance, delivery and voice changes. Immutable snapshots in a private SQLite index |
| Illustrate | Editable prompts, simple vector shapes, alternate versions, per-drawing approval, undo, redo and SVG export |
| Audition | 20 English profiles. Optional voice design from an original description using a configured worker |
| Review | Optional media edition with a timed script, approvals for casting choices and exported listening ballots |
| Animate | Separate AniCraft project and timed proof. Storyboard edits do not automatically rerender a movie |

A saved book and its illustration project are separate local files. Each volume keeps its own cast snapshot. Carrying a cast into a new volume does not link future edits across volumes. Save both. The editor has no autosave, cloud synchronization, automated full-book rendering, multi-user assignments or publishing service. A review is a local editorial choice. It does not certify a master. The [production plan](docs/STUDIO.md) describes future work through master handoff.

## Look up a character in story order

```sh
./voice-lab timeline manuscript.voice-lab.json --db private.sqlite --at 3
./voice-lab list
./voice-lab plan
```

The timeline command prints a revision digest. Pass a different draft to the same database to add a snapshot. A repeated import is idempotent. The SQLite database contains private manuscript text. The portable book remains the source of truth.

Passages are numbered from one in the interface. Each passage has a persistent ID. The order in the current revision determines which changes apply. Moving uniquely identifiable passages moves their changes. Rewritten, removed and ambiguous duplicate paragraphs can lose their assignments. Reattach an unresolved change or remove it explicitly before indexing. SQL rejects a dangling change and rolls back that import. The schema and queryable continuity view are in [story.sql](tools/story.sql).

## Optional engines and tests

See the [local setup and replay notes](docs/LOCAL.md) and [illustration example](docs/ILLUSTRATION.md). To test the public checkout with Playwright and Chromium available in the current Python environment, run the following from the project directory.

```sh
./voice-lab plan
python3 tools/author.py Workspace
python3 tests/author.py Workspace
python3 tests/story.py Workspace
python3 tests/series.py Workspace
python3 tests/art.py Workspace
```

The series test uses a synthetic 100,000-word book, changes the narrator near the end and starts two short sequels. It checks saved text, casting and character continuity. Audio previews are limited to one passage of up to 55 words and 360 characters at a time.

To check a private edition, run `./voice-lab check`, `python3 tests/browser.py Edition` and `./voice-lab reviews your-review.json`. Keep one export per reviewer session. The summary rejects duplicate ballot salts and mismatched study IDs. A salt helps catch accidental repeats. It cannot establish a reviewer’s identity.
