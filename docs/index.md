# Emby Prune

**Old movies and TV episodes on your Emby server cleaned up automatically** — based on
what *any* user actually watches, with a web GUI to review everything first.

![Review page](review.png)

<div class="grid cards" markdown>

-   :material-rocket-launch: **[Install](install.md)**

    `docker compose up -d`, open port 8585, connect Emby.

-   :material-scale-balance: **[Pruning rules](rules.md)**

    Watched and never-watched rules for movies and episodes.

-   :material-monitor-dashboard: **[Web GUI](gui.md)**

    Dry runs, review, history, settings and schedule.

-   :material-shield-check: **[Safety notes](notes.md)**

    Dry-run by default, deletion cap, keep tag and favourites.

</div>

## How a run works

```mermaid
flowchart TD
  trig([Built-in scheduler,<br>or a button on the Dashboard]) --> scan[Scan Emby<br>one paged request per user]
  scan --> rules{Stale by the rules?<br>last play by any user,<br>or added date if never played}
  rules -- no --> keep([Kept])
  rules -- yes --> prot{Protected?<br>unticked library, keep tag,<br>favourite, protected list}
  prot -- yes --> keep
  prot -- no --> review[Stale item, listed on the Review page<br>with reason, last watched and size]
  review --> mode{Dry run?}
  mode -- "yes (default)" --> log[Logged only]
  mode -- no --> cap[Safety cap<br>max deletions per run]
  cap --> del["Emby API<br>DELETE /Items/{id}"]
  del --> hist[(Run history in SQLite)]
  log --> hist
  hist -.-> notify[Webhook notification<br>Discord, Slack, ntfy, JSON]
```

## Features

| Feature | What you get |
|---|---|
| **Any-user watch logic** | An item stays as long as *someone* watched it recently |
| **Review before delete** | Every stale item with reason, last watched (and by whom), size; bulk delete or protect |
| **Safe by default** | Dry run, max deletions per run, re-check with Emby before each delete |
| **Never deleted** | Unticked libraries, the `keep` tag, favourites, the protected list, virtual episodes |
| **Built-in scheduler** | Cron with presets, no external cron needed |
| **Notifications** | Discord, Slack, ntfy or generic JSON webhooks |
| **Fast scans** | One paged request per user instead of one per item per user |
| **API** | Everything the GUI does is a JSON API |

!!! warning "Deleting is permanent"
    Items are removed through the Emby API, which deletes the files too. Start with dry runs.
