# Kevin Kam

https://seunghoon-kam.github.io

## Updating the site

The home pages, app pages and sitemap are generated. Do not edit them by hand.

1. Edit `assets/js/apps-data.js` (the array must stay strict JSON).
2. For a new app, add its search title, description, and category to `tools/seo.json`.
3. Set `SITE_CONTACT_EMAIL` to the address shown in the footer.
4. Run `python3 tools/build.py` and commit the result.

Removing an app: also delete its `apps/<slug>/` and `ko/apps/<slug>/` folders.
