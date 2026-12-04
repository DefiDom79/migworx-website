# Your website, www.migworx.co.uk

Everything on your website is in this folder. When something here changes, the website changes by itself within a minute.

## Change something
1. Open chatgpt.com/codex/cloud. Tap the name just above the message box, then **Cloud**, then **migworx-website**. (In the ChatGPT app: **Codex**, then **Cloud**, then **migworx-website**.)
2. Say what you want, the way you would text a mate:
   - "My number has changed to 07700 900123."
   - "Take York off the website."
   - "Put Surrey Row on the front page instead of Riversdale."
3. ChatGPT makes the change and opens a **pull request** (if it asks first, say yes). That is a change waiting for your OK. Open it and tap the **preview** link to see the site with the change made.
4. Happy? Tap **Merge pull request**, then **Confirm merge**. It is live within a minute. Not happy? Tell ChatGPT what to fix.

## Add a finished job
1. Open the **new-photos** folder here. Press **Add file**, then **Upload files**, pick your photos (up to 100 at a time), and press the green **Commit changes** button. Photos added to the ChatGPT chat itself do not reach the website.
2. Tell ChatGPT, for example: "I've put photos in new-photos from a job in Weybridge, the kitchen and the bathroom. Call it Weybridge. Some are from before we started."

Where a photo was taken is removed before it goes on the website.

## If something goes wrong
- **Nothing has changed after five minutes.** Every change is checked first, and one that would break a page is not put live. Tell ChatGPT: "The last change did not go live. Find out why and fix it."
- **You want the old version back.** Tell ChatGPT: "Undo the last change." In a hurry, do it in Cloudflare: **Workers & Pages**, the website, **Deployments**, the one before, **Rollback**.

## Keep these safe
- **Your domain name, migworx.co.uk, is paid for every year through Squarespace.** It is next due on 5 October 2027. If it lapses, the website and your email both stop.
- **This folder stays Private on GitHub.** The photos you upload say where your clients live. The website's own copies do not.
- **Your GitHub, Cloudflare and ChatGPT logins.** Anyone who has them can change the website.
