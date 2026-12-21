# Environment variables

All optional. The Emby/rule variables only seed the first-run settings; after that the GUI's `settings.json` is used.

| Variable | Default | |
|---|---|---|
| `TZ` | `UTC` | Time zone for the schedule |
| `WEB_PORT` | `8585` | GUI port |
| `WEB_USERNAME` / `WEB_PASSWORD` | – | Enable basic auth on the GUI |
| `EMBY_PRUNE_OIDC_*` | – | Single sign-on, see [below](#single-sign-on-oidc) |
| `EMBY_URL` / `EMBY_API_KEY` | – | Seed connection |
| `MOVIE_PRUNE_DAYS` (or `PRUNE_DAYS`) | 120 | |
| `MOVIE_NEVER_PLAYED_DAYS` | = movie days | |
| `MOVIE_BEFORE_YEAR` | 0 (off) | only prune movies released before this year |
| `TV_PRUNE_DAYS` | 90 | |
| `TV_NEVER_PLAYED_DAYS` | 180 | |
| `TV_BEFORE_YEAR` | 0 (off) | only prune episodes released before this year |
| `DRY_RUN` | `true` | Applies to scheduled runs |
| `MAX_DELETES` | 50 | 0 = unlimited |
| `KEEP_TAG` | `keep` | |
| `SCHEDULE_ENABLED` / `SCHEDULE_CRON` | `false` / `0 3 * * 1` | |
| `WEBHOOK_URL` | – | |

## Single sign-on (OIDC)

With an OpenID Connect provider such as authentik, the browser logs in there instead of with
basic auth. Create an OAuth2/OIDC application (confidential client, redirect URI
`<public URL>/auth/callback`, scopes `openid profile email`) and set:

| Variable | Value |
|---|---|
| `EMBY_PRUNE_OIDC_ISSUER` | issuer URL, e.g. `https://auth.example.com/application/o/emby-prune/` |
| `EMBY_PRUNE_OIDC_CLIENT_ID` | client ID |
| `EMBY_PRUNE_OIDC_CLIENT_SECRET` | client secret, or `EMBY_PRUNE_OIDC_CLIENT_SECRET_FILE` with a path |
| `EMBY_PRUNE_PUBLIC_URL` | the URL users open, e.g. `https://emby-prune.example.com` |
| `EMBY_PRUNE_OIDC_ALLOWED_GROUPS` | optional: comma-separated groups (`groups` claim) that may log in |
| `EMBY_PRUNE_OIDC_SESSION_HOURS` | optional, default 12 |

A browser without a session goes to `/auth/login` and comes back logged in (HttpOnly,
SameSite=Lax session cookie); `/auth/logout` ends it. Basic auth (`WEB_USERNAME` / `WEB_PASSWORD`) keeps working for scripts;
`/?local=1` asks for it in the browser. With SSO and no basic auth, nothing is open without a
session.
Sessions live in memory, so after a restart the next visit logs in again. The login is the
authorization code flow with PKCE, `state` and `nonce`; issuer, audience, expiry and nonce of
the ID token are checked.
### Limit where the web login works
| Variable | Default | Meaning |
|---|---|---|
| `EMBY_PRUNE_API_ALLOWED_IPS` | *(empty: any address)* | Comma-separated IPs/CIDRs, e.g. `192.168.1.10, 10.0.0.0/8`. When set, a request that authenticates with the basic-auth login (`WEB_USERNAME` / `WEB_PASSWORD`) from any other address is refused (403). An entry that is not an address or network is ignored and logged; a list with only such entries lets nobody in. A single sign-on session is not checked. |
| `EMBY_PRUNE_TRUST_PROXY` | `0` | `1` behind a reverse proxy: the client address is then the **last** `X-Forwarded-For` entry (the one your proxy added). Only set it when every request passes through such a proxy. |
