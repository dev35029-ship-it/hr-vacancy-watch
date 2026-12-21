# Validation notes

- 11 automated Python tests passed: labelled application deadlines, no guessing or ambiguous date selection, table deadlines, HR matching, closed/active/review statuses, day-of-deadline, URL/domain deduplication, first-run seeding, retry/no duplicate notices, separate reminders, test fixture scan, and public JSON export.
- Local manual-only scan/export passed against temporary state.
- HTML structure, YAML, JSON and browser JavaScript syntax checked.
- Live spot checks used short request timeouts and low notice limits; these were not full coverage tests. POWERGRID returned one HR-related notice with an unknown deadline. Cochin Shipyard and AIIMS Gorakhpur yielded some readable documents, but no matching notice in the limited scan. Other checked portals were blocked, temporarily inaccessible, required more specific URLs/links, or had no relevant documents within the limited crawl. In particular NTPC refused automated access, BEL robots.txt was unavailable, and the IBPS listing returned an HTTP error in this environment.
- The optional Chromium renderer and actual mobile/desktop visual rendering could not be exercised here because a browser executable was unavailable. The workflow installs Chromium in the GitHub runner; verify the webpage and dynamic-source health after the first deployment.
- The real Telegram API and GitHub Pages deployment have not been tested because no user credentials/account were connected. The setup guide includes a dedicated test-telegram workflow input, and the real dashboard starts with no vacancy data.
- Some official source links are portal starting points, not a guarantee of complete automatic coverage. The manual correction path is an essential fallback.
