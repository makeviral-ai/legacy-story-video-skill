# legacy-story-video

Turns a real life story, founder story or family story into a short 3D animated film with MakeViral. The
characters tell the story in their own lip-synced voices, and the film ends on the person's real photos.

**Example prompt**

> Make a legacy story of my bakery: I started with one oven in my mom's kitchen in 2014, a chain offered to
> buy my recipes in 2019 and I said no. Today we have 4 shops. Here is a link to a photo of me.

**What it does**

1. Takes the story, the photos (people, a logo, places) and the real photos for the ending.
2. Reads the options and the exact price from MakeViral (`legacy_story_guide`, `check_legacy_story`, both
   free), asks for consent for the photos and for the user's OK.
3. Starts the film (`start_legacy_story`). MakeViral writes the script and makes the characters, places,
   voices, captions and music.
4. Waits for it (`get_legacy_story`, about 10 to 15 minutes) and downloads the MP4.
5. On request, adds a title card, a closing voice line (`create_voice`), a talking photo
   (`start_talking_video`) or the user's own music with `scripts/assemble.py`.

The price comes from MakeViral's free price check, before anything is spent. A scene that fails gives its
credits back.

Needs: a MakeViral account and the MakeViral MCP. Python 3 and ffmpeg only for the extras.
