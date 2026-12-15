---
name: legacy-story-video
description: Turn a real life story, founder story or family story into a short 3D animated film (Pixar-like look) where the characters tell it in their own lip-synced voices, ending on real photos, with MakeViral. Use when the user asks for a legacy story, a founder story video, "my life as an animated movie", a company origin story or a tribute to a family member. MakeViral writes and makes the film from the story; the skill shows the price first, downloads the MP4 and can add the user's own extras.
---

# Legacy Story video

MakeViral makes this film from the user's story and photos: the script, the characters (from the photos,
keeping the faces), the places, the lip-synced voices, the captions, the music and the real-photo ending.
This skill collects the story and the photos, shows MakeViral's price, starts the film, waits for it,
downloads it, and can add the user's own extras on this computer with `scripts/assemble.py` (free). The
film uses credits from the user's MakeViral account.

## Rules

- Never call a tool that spends credits (`start_legacy_story`, `create_voice`, `start_talking_video`)
  before the user says OK to the price.
- Use only the MakeViral tools and fields you see in the tool list. Read each tool's description. If a call
  returns an error, read it and fix the input. Do not guess tool names.
- Photos of people only after the user confirms that everyone in them is the user or a person who agreed,
  and that no one is a child. Then send `photosConsent` true. No public figures from photos.

## 0. Check the setup (free)

1. The MakeViral MCP must be connected (tools such as `get_account`, `legacy_story_guide`,
   `check_legacy_story`, `start_legacy_story`, `get_legacy_story`). If it is not:
   - Claude Code: `/plugin marketplace add makeviral-ai/skills`, then `/plugin install makeviral@makeviral-skills`.
     Or: `claude mcp add --transport http makeviral --scope user https://www.makeviral.ai/mcp`.
     Then run `/mcp` and sign in to MakeViral.
   - Other agents: add the remote MCP server `https://www.makeviral.ai/mcp` (Streamable HTTP, OAuth sign-in, no API key).
2. Call `get_account` and tell the user their credit balance. No account yet: https://makeviral.ai.

## 1. Collect the story and the photos

Ask for:
- the story in the user's own words: who, where, the turning points, the real names, numbers and years;
- optional photos that become characters or places: a person, a logo, a screenshot, a place. Give each one
  a short id (`r1`, `r2`), a `kind` (person, logo, screenshot, place, other), the `name` the story uses and
  an optional `note` ("me at 30", "our first office");
- optional real photos for the ending (up to the number the guide allows);
- the length (30, 45 or 60 seconds) and the language, only if the user cares.

The photos go to MakeViral as public https links (`photoUrl` of a reference, `proofPhotoUrls`). In a chat
app that attaches files to tool calls, they can go as files (`referencePhotos`, `proofPhotos`). If the user
has no links, offer to make the film without photos (the characters come from the story's words), or to
make it on https://makeviral.ai/legacy-story, where they can upload the photos.

## 2. Options and price (free)

1. Call `legacy_story_guide` with the `references` (ids, kinds and names, no photos) and `proofCount`. It
   returns the options (video models, sizes, music, looks, voices, lengths, languages) with prices. Use
   MakeViral's defaults unless the user asked for something else.
2. Call `check_legacy_story` with the `story`, the same `references`, `proofCount` and options. It gives the
   exact price in credits and charges nothing.
3. Tell the user: the length, the look, the price and their balance. Say that a scene that fails gives its
   credits back. Ask the consent question about the people in the photos. Wait for the OK.

Own script (optional): if the user wants to write or approve the exact lines, write the script with the
rules and the JSON shape that `legacy_story_guide` returns and send it as `draft` to `check_legacy_story`.
Its answer shows the script as it will be made and the price without the writer. Show it to the user,
then use the same `draft` in step 3.

## 3. Make it (spends credits)

1. Call `start_legacy_story` with the `story`, the `references` with their `photoUrl`, the `proofPhotoUrls`,
   the options you checked, and `photosConsent` true when there are photos. It returns a story `id` at once.
2. Call `get_legacy_story` with the `id` and `wait` true. Repeat until `status` is "completed" or "failed".
   A film takes about 10 to 15 minutes: after a few calls, tell the user it is still working and give them
   the `pageUrl` to watch it.
3. Completed: download `videoUrl` into a work folder, for example
   `curl -L -o makeviral-<short-title>/video.mp4 "<videoUrl>"`. Failed: tell the user the error and the
   credits that came back.

## 4. Extras (optional)

Only if the user asks for something more, for example a title card, a closing voice line, their logo or
their own music:

1. Run `python3 "${CLAUDE_SKILL_DIR}/scripts/assemble.py" --check` (other agents: `scripts/assemble.py`
   next to this file). It needs Python 3 and ffmpeg.
2. A voice line: `list_voices` (free), then `create_voice` with the text and a `voiceId`, after the user's
   OK on its price. A closing shot where the real person speaks from their own photo: `start_talking_video`
   with `quoteOnly` true first for the price, then without it, and `get_talking_video` with `wait` true.
3. Write `makeviral-<short-title>/timeline.json`. The MakeViral film keeps its own sound and captions:

```json
{
  "captions": {"style": "sentence"},
  "scenes": [
    {"card": "OUR STORY", "duration": 1.5, "color": "#101828"},
    {"clip": "video.mp4", "keepAudio": true},
    {"image": "logo.png", "voice": "<create_voice url>", "line": "Thank you for being part of it.", "move": "zoom-in"}
  ]
}
```

   Add `"music": "<path>", "musicVolume": 0.1` only with a music file the user has the right to use.
4. Run `python3 "${CLAUDE_SKILL_DIR}/scripts/assemble.py" makeviral-<short-title>/timeline.json -o makeviral-<short-title>/final.mp4`.

## 5. Deliver

Give the user the MP4 path, the `saveUrl` (a page that saves the video to a phone), the credits used
(`creditsCharged` minus `creditsRefunded`, plus any extras) and the balance from `get_account`. Say that
the `pageUrl` lets them make one scene again or change the music on the MakeViral website.
