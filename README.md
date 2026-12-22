# The Healthcare Files

Tools for collecting hospital directories and checking public price file indexes. This repository has no automatic collection schedule.

Run the offline checks with Python 3.9 or newer.

    python3 -B -m unittest -v test_collection

## Local collection

* `python3 bot/refresh_list.py` reads three public CMS directories and adds new hospitals to the local CSV. The initial file contains only its header. Keep a copy of your local changes before refreshing.
* `python3 bot/index_headers.py` checks five Arkansas Blue Cross index addresses. It prints HTTP status and available metadata as JSON. Redirects and unsupported HEAD requests need review. A successful header check alone does not establish file quality.

The manual GitHub workflow runs synthetic checks only. Neither collector publishes results or writes to cloud storage.

The hospital directory code was adapted on December 22, 2026 from The Healthcare Files' original collector to support an empty registry and standard-library HTTP requests. See LICENSE for the GNU Affero General Public License v3.
