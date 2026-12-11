# Contributing

The most useful contributions need no Python: the companies, roles and skills the tool knows are JSON files in `jobalert/catalog/`. Whatever you change, run the tests before you send it:

```
py -m unittest discover -s tests
```

They run offline in under a second. A pull request should keep them passing and add a test for what it changes.

## Add a company to the shared list

`jobalert/catalog/companies.json` is the list everyone gets when they save their profile. Add a company that hires tech people in Bangladesh, or a remote-first company that hires from Bangladesh.

1. Find its careers page and check that the tool can read it:

   ```
   py -m jobalert.sources.discover "Company Name"
   py -m jobalert.sources.discover https://company.com.bd
   ```

   It prints each page it finds, with its type and current postings. Prefer a hiring system (lever, greenhouse, ashby, smartrecruiters, recruitee, easyjobs) over a plain page: its feed is more reliable. If nothing is found, find the careers page yourself and test it in the app (Companies → Add this page anyway → Test). Don't add it if it shows no postings at all, unless the company has no openings right now.
2. Add an entry, keeping Bangladesh companies before the `"board": "global"` ones and each group in A–Z order:

   ```json
   {"name": "Company Name", "url": "https://jobs.lever.co/companyname", "type": "lever"}
   ```

   - **type**: what `discover` printed, or `html` for a plain careers page.
   - **location** (optional): a regex such as `"Dhaka|Bangladesh"`. Use it for a multinational, to keep only its Bangladesh roles.
   - **board** (optional): `"global"` for a remote-first company. Its roles go to the Global remote board, and only users who want remote jobs get it.
3. Run the tests. `test_shared_list_is_valid` checks every entry.

## Add or improve a role

A role in `jobalert/catalog/roles.json` decides which titles count as that job. Copy the closest existing role and change:

- **id, name, description, aliases**: how it shows in the app. Aliases also help the CV reader suggest it.
- **keywords, short_keywords, post_keywords, remote_queries, remote_broad_queries**: what each source searches for.
- **strong_title**: a regex for titles that are clearly this job anywhere ("React Developer").
- **weak_title**: a regex for vague titles kept only at a tech company, in an IT category or on a careers page ("Web Developer").
- **exclude**: a regex for look-alikes to drop ("Business Developer", "Fashion Designer").
- **software_text, software_title, software_company**: words that show a remote posting is tech work.
- **core_skills**: ids from `skills.json`, used for the fit score. Add a missing skill there first (`id`, `name`, a case-insensitive `pattern`, `category`).

Then add the role to `ROLE_TITLES` in `tests/test_filters.py`, with real titles from job boards:

- **strong**: titles that must be kept at any company.
- **weak**: titles kept only at a software company.
- **drop**: look-alikes that must never be kept.

`test_every_role_has_titles` fails until you do. When you find a title the filter gets wrong for an existing role, add it to that list first, then fix the regex.

To see the whole search a profile would build without saving anything:

```
py -m jobalert.profile --roles frontend backend --level mid --skills react laravel
```

## Code

- **Layout:** the README has a table of where things are. A new job source goes in `jobalert/sources/` and is registered in `SOURCES` in `jobalert/check.py`.
- **Dependencies:** Python's standard library only. Optional extras are imported only where they are used, and the tool works without them.
- **Lint:** `py -m pyflakes jobalert tests` should print nothing.
- **Privacy:** never commit `config.json`, `jobs.db`, a CV or a login session (`.gitignore` covers them). Keep personal details out of test data.
