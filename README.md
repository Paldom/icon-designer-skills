<p align="center">
  <img src="assets/icon.svg" alt="icon-designer-skills icon" width="128"/>
</p>

# Icon Designer Skills

**Get an app or package icon from your coding agent: an object people can name, an SVG you can edit, and every file the platforms ask for.**

[![CI](https://github.com/Paldom/icon-designer-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/Paldom/icon-designer-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![skills.sh](https://skills.sh/b/Paldom/icon-designer-skills)](https://skills.sh/Paldom/icon-designer-skills)

> 💡 **Brief** → ✏️ **2–4 SVG candidates** → 🔍 **Critique down to 16 px** → 👆 **You pick** → 📦 **Every platform file**

<p align="center">
  <img src="assets/gallery.png" alt="Eight icons made with these skills, an open book, a round table, a flask, a hex nut, a clapperboard, a computer screen, a razor and a phone with a lens, each shown at three sizes" width="720"/>
  <br/><sub>Icons drawn with these skills and used by other public repositories of the same owner, at 76, 32 and 16 px.</sub>
</p>

Four [Agent Skills](https://agentskills.io) for developers who ship packages, command-line tools and side-project apps without a designer. They settle what a one-line request leaves open: which object stands for the product, whether it still reads at 16 px, and which platform wants rounded corners.

## What you get

- 🎯 **An idea before a drawing.** Three to five concepts from your README or one sentence, each a thing you can name, checked against the clichés of your category.
- ✏️ **An icon that is code.** A clean 1024×1024 SVG with flat colours and Apple-style continuous corners. No embedded images, no fonts, no gradients.
- 🔍 **A review of pixels, not of code.** Every candidate is rendered down to 16 px and scored with reasons. The choice stays yours.
- 📦 **The whole set in one go.** Favicon, web app, App Store, Google Play, macOS and GitHub files, with rounded or square corners where each platform wants them.
- 🔒 **Local and careful.** The scripts use only the Python standard library, make no network calls, and never overwrite an exported file unless you agree.

## Quick start

You need an agent that reads Agent Skills (Claude Code, Codex, Cursor and others), Node.js for `npx`, and `python3` 3.10 or newer. Current macOS can render SVG by itself; elsewhere install a renderer first, for example `apt install librsvg2-bin`.

```bash
npx skills add Paldom/icon-designer-skills
```

Then ask in plain words, or call a skill by name:

```text
icon ideas for this repo
/icon-draw concept 2 from the brief
does it still read at favicon size?
I pick number 3, export the favicons and the store icons
```

Everything lands in one folder you can review and commit:

```text
icon-design/
├── brief.md          concepts, palette, recommendation
├── candidates/       1-lighthouse.svg, 2-harbor-crane.svg, ...
├── renders/          PNGs at 512, 64, 32 and 16 px, and a preview page
├── icon.svg          the one you picked
└── export/           the platform files
```

| Other ways to install | Command |
| --- | --- |
| Specific agents | `npx skills add Paldom/icon-designer-skills -a claude-code -a codex` |
| GitHub CLI 2.90 or newer | `gh skill install Paldom/icon-designer-skills` |
| One skill, pinned to a release | `gh skill install Paldom/icon-designer-skills icon-export --pin v0.5.0` |
| Claude Code plugin | `/plugin marketplace add Paldom/icon-designer-skills`, then `/plugin install icon-designer-skills@icon-designer-skills` |

## Skills

| Skill | Use it when | What you get | Try |
| --- | --- | --- | --- |
| [`icon-brief`](skills/icon-brief/) | You need an idea, not a file yet | `brief.md` with 3–5 concepts, the palette, what each one risks at 16 px, and a recommendation | `/icon-brief a CLI that backs up dotfiles` |
| [`icon-draw`](skills/icon-draw/) | You know what the icon should show | 2–4 candidate SVGs that pass a safety and format check | `/icon-draw concept 2 from the brief` |
| [`icon-critique`](skills/icon-critique/) | You have an icon and want to know if it holds up small | Renders at four sizes, a scored table, and small fixes if you ask for them, saved beside the original | `/icon-critique assets/icon.svg` |
| [`icon-export`](skills/icon-export/) | You picked an icon and need the files | The platform set below, size-checked, plus the HTML tags and web manifest entries | `/icon-export icon-design/icon.svg` |

## How it works

Each skill also works alone. For a new icon, run them in this order:

1. **[Required]** `icon-brief` proposes objects, not arrangements of shapes. An idea that can only be described as "two chevrons over a bar" is reworked or dropped.
2. **[Required]** `icon-draw` turns the concepts into separate candidates, so you compare real drawings instead of descriptions.
3. **[Required]** `icon-critique` renders and scores them, then stops and asks you to pick. It never promotes a winner by itself.
4. **[Afterward]** `icon-export` writes the platform files from the one you picked, and can wire them into your site.

To run all of it in one supervised session, paste the goal prompt from [docs/setup-prompt.md](docs/setup-prompt.md).

### What gets exported

| Target | Files | Corners |
| --- | --- | --- |
| Web | `favicon.ico` (16, 32, 48), `icon.svg`, `icon-192.png`, `icon-512.png` | Rounded |
| Web, masked by the device | `apple-touch-icon.png` (180), `icon-mask-512.png` | Square |
| App Store | `appstore-1024.png`, no alpha channel | Square |
| Google Play | `play-store-512.png`, 32-bit | Square |
| macOS | `icon.iconset/`, and `icon.icns` when run on a Mac | Rounded, inset like other Mac icons |
| GitHub | `social-preview-1280x640.png`, `avatar-512.png` | Square |

## Where the rules come from

The main drawing rule is measured: 66 candidate icons for 22 projects, ranked by the maintainer, then compared by how much of the canvas the drawing covers at 64 px.

| Drawing covers | Rejected outright |
| --- | --- |
| Under about 10% of the canvas | 41% |
| In between | 22% |
| Over about 15% | **0%** |

So the skills ask for solid shapes with details cut out of them, and avoid subjects that are only lines, such as a compass or a stethoscope. The number of shapes predicted nothing, so there is no limit on it. This is one person's taste from one session: a good default, not a law.

## When to use it

| Use it when | Look elsewhere when |
| --- | --- |
| You want one simple mark for an app, a package or a repository | You need a full brand identity: wordmark, typography, colour system |
| A dark grey tile with one light symbol suits you, or you will say what to change | You want photos, 3D, gradients or detailed illustration |
| You want the source as SVG and the files to be reproducible | You need a set of matching interface icons |

- **The critique finds failures, it does not rank winners.** In a blind test on 15 icons it agreed with the maintainer on every weak one and missed two of the three favourites.
- **No Icon Composer file.** The App Store PNG is flat, which Apple [still accepts](https://developer.apple.com/design/human-interface-guidelines/app-icons). A layered Liquid Glass icon has to be finished in Apple's Icon Composer.
- **No Android launcher layers.** Adaptive and themed icons belong to the app project. The reference in `icon-export` has the sizes.
- **Not a trademark search.** The skills avoid copying well-known marks, but nobody checks a register.
- **Agents do not always pick the right skill by themselves.** In a test with the model Sonnet 5.6 on 31 December 2026, they picked `icon-draw` for 7 of 8 requests that needed it, `icon-brief` and `icon-export` for 6 of 8, and `icon-critique` for 4 of 8. No skill was picked when it should not be. Type its name, such as `/icon-critique`, to be sure.
- **Not yet compared with an agent that has no skill.** The skills carry graded test cases, but only the choice of the skill is measured so far.

## Repository structure

```
skills/           # the four skills: SKILL.md, evals/, scripts/, references/
docs/             # setup prompt, authoring guide, eval method, README standard
assets/           # icon, and the gallery picture with its SVG source
scripts/          # validator, trigger scoring and the live-eval harness
skills.sh.json    # grouping for the skills.sh page
.claude/          # hooks and the bundled add-skill / publish-repo skills
.claude-plugin/   # plugin and marketplace manifests
```

Agent instructions are in [AGENTS.md](AGENTS.md). `make check` runs the full gate, and CI runs it on every pull request.

## Contributing and support

Contributions are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) has the skill-proposal process and the checklist, and the [Code of Conduct](CODE_OF_CONDUCT.md) applies. Questions go to [SUPPORT.md](SUPPORT.md), bugs and ideas to the [issue templates](../../issues/new/choose), security problems privately as [SECURITY.md](SECURITY.md) describes.

## License

[MIT](LICENSE) © 2026 Paldom

<!-- attribution:start -->
---

[![Built with skillskit](https://img.shields.io/badge/built%20with-skillskit-F5A623)](https://github.com/Paldom/skillskit)

Scaffolded with [skillskit](https://github.com/Paldom/skillskit) — eval-first Agent
Skills tooling. This line is yours to delete; nothing checks for it.
<!-- attribution:end -->
