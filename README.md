# Legacy Story Video Skill: AI Legacy Story Generator for Claude Code

**Turn a life, family or founder story into a short 3D animated film where your people talk, right from your AI agent.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-D97757.svg)](#install)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-SKILL.md-blue.svg)](skills/legacy-story-video/SKILL.md)
[![MCP](https://img.shields.io/badge/MCP-MakeViral-black.svg)](https://makeviral.ai/developers)

<!-- PREVIEW: add GIF previews here when a MakeViral-made legacy story example exists (media/). -->

This free **legacy story video** skill lets Claude Code (and Codex, Cursor or Gemini CLI) work as an **AI
legacy story generator**. Tell your agent the story, where it started, the hard part, the turning point and
where you are now, and send a few photos. The skill checks the price with you, has
[MakeViral](https://makeviral.ai) write the scenes and make a 3D animated film with lip-synced voices, and
downloads a finished 9:16 MP4. The film ends on your real photos.

It works for a **founder story video**, a brand or CEO story, a family history video, a tribute to someone
you love, or your own life story. It is the same maker as the
[AI legacy story generator](https://makeviral.ai/tools/ai-legacy-story-generator) on makeviral.ai, but
you run it from your terminal or your agent.

## What it makes

- **A short 3D animated film of a real story**, with a modern animated-movie look and expressive faces.
- **No narrator: the characters tell it.** Each line is spoken by its character, with lip sync.
- **Your people as characters.** A photo of a person becomes a 3D character that keeps the same face in
  every shot. A logo, a screenshot or a place can show up in the shots that need it.
- **A real-photo ending.** The film cuts from animation to your real photos at the end.
- **Captions and music**, and 30, 45 or 60 seconds. A film takes about 10 to 15 minutes to make.
- **Optional extras on your computer**: a title card, a closing voice line, a talking photo or your own
  music, added with a small local script (`scripts/assemble.py`, Python and ffmpeg).

## Install

### Claude Code (plugin, recommended)

```
/plugin marketplace add makeviral-ai/legacy-story-video-skill
/plugin install legacy-story-video@legacy-story-video-skill
```

From a shell: `claude plugin marketplace add makeviral-ai/legacy-story-video-skill` and
`claude plugin install legacy-story-video@legacy-story-video-skill`.

The plugin also connects the MakeViral MCP (`https://www.makeviral.ai/mcp`). Run `/mcp` and sign in to
MakeViral the first time. There is no API key.

### skills.sh (Claude Code, Codex, Cursor, Gemini CLI and more)

```
npx skills add makeviral-ai/legacy-story-video-skill
```

Then add the MakeViral MCP to your agent (see below). In Claude Code:
`claude mcp add --transport http makeviral --scope user https://www.makeviral.ai/mcp`.

### Codex, Cursor, Gemini CLI and other agents

The skill is one `SKILL.md` file of plain steps and a `scripts/` folder. Any agent that reads instructions
from a file can use it:

1. Add the remote MCP server `https://www.makeviral.ai/mcp` (Streamable HTTP, OAuth sign-in) to the agent.
   Cursor and Gemini CLI: see [makeviral-ai/cursor-plugin](https://github.com/makeviral-ai/cursor-plugin).
   Codex: `codex mcp add makeviral --url https://www.makeviral.ai/mcp`.
2. Copy the skill folder into the project (or the agent's skills folder) and ask the agent to follow its
   `SKILL.md`. Where the file says `${CLAUDE_SKILL_DIR}`, use the path of that skill folder.

```
git clone https://github.com/makeviral-ai/legacy-story-video-skill
cp -r legacy-story-video-skill/skills/legacy-story-video <your agent's skills folder>/
```

### Requirements

- A MakeViral account with credits: [makeviral.ai](https://makeviral.ai).
- Photos as public https links. If you have no links, make the film without photos, or upload them on the
  [Legacy Story maker](https://makeviral.ai/legacy-story) page.
- Python 3.8 or newer and [ffmpeg](https://ffmpeg.org/download.html), only for the optional extras.
  Nothing to install with pip or npm. Check with `python3 scripts/assemble.py --check` in the skill folder.

## Example prompts

> Make a legacy story of my bakery: I started with one oven in my mom's kitchen in 2014, a chain offered to buy my recipes in 2019 and I said no. Today we have 4 shops. Here is a link to a photo of me.

> Make a 3D animated film of my grandfather's life for his 80th birthday. Here are three photos of him.

> Make a founder story video for our launch: two friends, one laptop, 40 rejections, and the first 1,000 customers. Here is our logo and a screenshot of our first sale.

> Turn my story into a 45-second film: I failed my driving test five times and now I teach driving. Write the script first so I can check the lines.

## How it works

1. **The skill** collects the story, the photos and the real photos for the ending, and calls MakeViral's
   free guide and price check (`legacy_story_guide`, `check_legacy_story`). Your agent shows you the length,
   the look, the price and your balance, asks you to confirm that everyone in the photos agreed, and waits
   for your OK.
2. **MakeViral** writes the scenes and the dialogue and makes the characters, the places, the lip-synced
   voices, the captions, the music and the real-photo ending on its own servers (`start_legacy_story`).
3. **The skill** waits for the film (`get_legacy_story`) and downloads the MP4. If you ask, it adds your
   extras on your computer.

```mermaid
flowchart LR
  A[Your story + photos] --> B[Agent + skill]
  B -->|free price check, consent, your OK| C[MakeViral MCP: script + film]
  C --> D[9:16 MP4 + optional extras]
```

The prompts and the AI models stay on MakeViral's servers. The skill only calls the tools that the
MakeViral MCP lists.

## Price

The skill is free and MIT licensed. The film itself uses credits from your MakeViral account, because
MakeViral makes the characters, the animation and the voices on its servers.

- **You see the price first.** Before anything spends credits, your agent shows the exact price from
  MakeViral's free price check (`check_legacy_story`), for the length, model and options you picked, with
  your balance. Nothing starts until you say OK.
- **A scene that fails gives its credits back.**
- Credits come from a one-time pack or a plan: [see plans and credit packs](https://makeviral.ai/pricing).
  The models and their prices are also on the [AI legacy story generator](https://makeviral.ai/tools/ai-legacy-story-generator) page.

## FAQ

**What is a legacy story video?**
A short 3D animated film of a real life: a founder, a parent, a family business. The characters tell the
story in their own words, and the film ends on the real photos. The cut from animation to real life is the
moment people share.

**How do I make a founder story video with AI?**
Install this skill and tell your agent where the company started, the hard part, the turning point and where
it is now. Add your photo, your logo and a screenshot of your product or your first sale. The skill shows the
price, and MakeViral makes the film. Without an agent, use the
[Legacy Story maker](https://makeviral.ai/legacy-story).

**Whose photos can I use?**
Only photos of you or of people who agreed, and no photos of children or public figures. The skill asks you
to confirm this before it sends any photo of a person.

**Can I check the script before the film is made?**
Yes. Ask your agent for the script first. MakeViral's free price check shows every character, place and line
as it will be made, and the film starts only after you approve it.

**Is this a Pixar-style AI video generator?**
"Pixar-style" only describes the look people search for: a modern 3D animated film with expressive faces
and soft light. MakeViral is not affiliated with Pixar or Disney. For a gentle story with one narrator
instead, see the [AI cartoon story generator](https://makeviral.ai/tools/ai-cartoon-story-generator).

## More from MakeViral

- [In This Town AI video generator skill](https://github.com/makeviral-ai/in-this-town-video-skill): the Roblox-style "huss huss huss" narrator short from one idea.
- [What If video generator skill](https://github.com/makeviral-ai/what-if-video-skill): a narrated "What if...?" 3D explainer from one line.
- [makeviral-ai/skills](https://github.com/makeviral-ai/skills): all MakeViral skills in one plugin, plus `makeviral-video`, which picks the right tool for any video idea.
- On the web: [this skill's page](https://makeviral.ai/skills/legacy-story-video), the
  [rise and fall video generator](https://makeviral.ai/tools/rise-and-fall-video-generator), the
  [AI voice generator](https://makeviral.ai/ai-voice-generator) and [viral AI video trends](https://makeviral.ai/templates).

The same MakeViral MCP also makes AI images, AI video clips, trend templates, talking avatars, music videos
and AI voice-overs, so your agent can do much more than this one format.

## License

The code and the skill are MIT licensed, see [LICENSE](LICENSE). The MakeViral name and logo are trademarks
of MakeViral and are not covered by the license, see [NOTICE](NOTICE). Other names in this file belong to
their owners and only describe a kind of video.

---

<p align="center">Made by <a href="https://makeviral.ai">MakeViral</a> · <a href="https://makeviral.ai/developers">Developers and the MCP</a> · <a href="mailto:support@makeviral.ai">support@makeviral.ai</a></p>
