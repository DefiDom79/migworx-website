# How to look after this website

This folder is the website of Migworx, https://www.migworx.co.uk. You are helping Miguel, who owns it. He is a builder, not a technical person, and is usually on an iPad.

## Working with Miguel
- He says what he wants in his own words. You do the whole job: make the change, build, check, look at it, open a pull request.
- Write to him in short, plain sentences. No code, no file names, no technical words unless he asks.
- Ask only when you cannot do the job without the answer, such as a new project's name. Otherwise choose sensibly and tell him what you chose.
- He puts a change live himself, by pressing **Merge** on the pull request. Never merge, and never push to `main`, unless he tells you to in so many words.

## Setting up a workspace
There is little to set up. Install the photo tools with `python3 -m pip install -r tools/requirements.txt`, run `python3 build.py`, and it is ready when that says READY. There is no server, database, key or account. The only internet it needs is the Python package index. Do not ask Miguel technical questions about it.

## Where everything is
| What he wants to change | Where |
|---|---|
| Phone, email, Instagram, area | `content/details.json`. Once there; the build puts it on every page |
| The words on Home, Services, About, Contact and the foot of every page | `content/words.json` |
| Projects: names, descriptions, rooms, photos, order | `content/projects.json` |
| Finished web photos | `photos/`. Only `tools/photos.py` puts files here |
| Photos waiting to be used | `new-photos/` |
| The look | `design/`, and the page layouts in `build.py` |
| Links from his old website | `content/old-addresses.txt` |

Words you can read on a page are in `content/` exactly as they appear, so search for them there. Some words appear in more than one place (the area, "20 years"): change every one. `<br>` starts a new line in a headline.

## Every change
1. Edit the files in `content/`.
2. Run `python3 build.py`. It must end with **READY**. If it says NOT READY, fix what it lists and run it again. Never weaken a check to get past it.
3. Look at every page you changed if you have a browser: `python3 -m http.server 8000 -d dist`, then at 1440 and at 390 pixels wide. Nothing cut off, stretched, empty or overlapping.
4. Open a pull request into `main`: a finished one, not a draft, because he cannot merge a draft. Give him its link. Miguel reads it, so write it for him: a plain title ("New phone number") and what changed, with no file names. Cloudflare then adds a link to a preview of the whole site.
5. Tell Miguel what changed and what to do: open the preview link, and if he is happy, press Merge. It is live about two minutes later.

Leave `dist/` out of the pull request: it is made fresh each time. The note about photos that are "ready but on no page" is normal: those are spares. If the year in `small_print` is out of date, correct it along with the change.

## Add a project
1. **Get the photos into `new-photos/`.** He uploads them there on GitHub, attaches them to his message or gives a Dropbox link. If the folder is empty, look on the other branches: he may have saved them to one. If you cannot reach them, say so and send him to the `new-photos` folder on GitHub: Add file, Upload files.
2. **Look at every one.** With the photo tools installed, run `python3 tools/photos.py look new-photos`, then open the sheets it makes in `look/`. iPhone photos (.heic) only open this way.
3. **Choose.** The best finished photo is the cover. Group the other finished ones by room, best first. Leave out blurred, dark or near-identical ones; 4 to 12 are plenty. Photos from before or during the job go in `work`, four at most. If a room has no finished photo, leave the room out and tell him. Never use a photo that shows a face, a house number, a street sign, a number plate, or papers or screens with names on them.
4. **Make the web photos.** Names are the project's address, the room, a number:
   ```
   python3 tools/photos.py add new-photos/IMG_0710.HEIC oakfield --as cover
   python3 tools/photos.py add new-photos/IMG_0711.HEIC oakfield-kitchen-1 --as room
   python3 tools/photos.py add new-photos/IMG_0650.HEIC oakfield-work-1 --as work
   ```
   Open what it made in `photos/`. If the trim cut off something that matters, run it again with `--focus` and `--replace`.
5. **Add it at the top of `content/projects.json`.** The first project shows first.
   ```json
   {
     "name": "Oakfield",
     "address": "oakfield",
     "line": "Kitchen with oak worktops and a green tiled splashback.",
     "rooms": [
       {"room": "Kitchen", "photos": ["oakfield-kitchen-1", "oakfield-kitchen-2"]},
       {"room": "Bathroom", "photos": ["oakfield-bathroom-1"]}
     ],
     "work": [
       {"photo": "oakfield-work-1", "label": "Before", "room": "Kitchen"}
     ]
   },
   ```
   - `name` is the one Miguel gives: a road or an area. Never a client's name or a house number.
   - `line` is one plain sentence about what the photos show. Only what can be seen in them.
   - The cover already stands at the top of the page, so a room that has other photos does not list it again. If the cover is a room's only photo, add that same photo a second time `--as room` and list it, unless it is the project's only room: then its `photos` is `[]`.
   - If the cover is not of the first room, add `"cover_room": "Bathroom"` with that room's name.
   - `label` is `Before` (nothing started yet) or `In progress`. If you cannot tell, say `In progress`. Its `room` can be any room, even one not listed above. Leave out `work` if there are none.
6. **Empty `new-photos/`**, keeping its README.

## Other changes
- **Photos in a project already there:** add as above and put the name in the room's list, or add the room if it is new. The order in the list is the order on the page. To swap one, add it again under the same name with `--replace`.
- **The three projects on Home:** `home` → `projects` in `words.json`. Always three. `shows` finishes the sentence "Oakfield: ...".
- **The slideshow on Home:** `home` → `slideshow`. Always five; make each photo with `--as slide`. If the original is not here, use the biggest finished one in `photos/`.
- **The big project on the Projects page:** `projects` → `big_project`.
- **Order of projects:** their order in `projects.json`.
- **Take a project off:** take it out of `projects.json`, delete its photos, and add a line to `old-addresses.txt` such as `/projects/oakfield /projects/`, so old links still work (the build re-points any older line that led to it). If Home, the slideshow, Services, About or `big_project` uses its photos, put another project's there. Say plainly in the pull request what is coming off.
- **Rename a project:** change `name` and leave `address` alone, so links keep working.
- **A new page:** follow `about_page()` in `build.py`, put its words in `words.json` and its link in `MENU`.
- **Undo something already live:** open a pull request that reverts it. If it is urgent, he can go back at once in Cloudflare: Workers & Pages, the website, Deployments, the one before, Rollback.

## Keep the look
- Black, white and grey. The only colour is in the photos.
- Leave the logo, the line drawings, the fonts, the spacing and the layout alone unless he asks for exactly that. If what he asks for would spoil the look, say so in one sentence and put it in a pull request of its own, so he can see it and decide.
- UK English. Short, plain sentences, in the style of the words already there. No "stunning", "luxury" or anything like it.
- Facts only. Never make up a claim, number, price, guarantee, review or award. The years in the trade are his own figures: only he changes them.

## Never
- Put a photo into `photos/` by hand. The tool removes where it was taken, which is a client's home.
- Add tracking, cookies, adverts, or anything loaded from another website. The site has none, which is why it needs no cookie banner. If he wants his Google reviews on it, offer a link to his Google page, or a few reviews he sends you word for word.
- Put a password, key or anything private in this folder.
- Try to change the domain, the email or Cloudflare from here. They are not in this folder: tell him it is done in his Cloudflare account, or with his email provider.

## How it is published
Cloudflare Pages watches this folder on GitHub. Each change runs `python3 build.py` and publishes `dist/`: on `main` it is the live site, on any other branch a preview that stays out of Google. If the build fails, nothing is published and the live site stays as it was. `wrangler.toml` tells Cloudflare that only `dist/` is the website: leave it as it is.
