# When a call is refused or comes back empty

Say what happened in plain words, go on with what is left, and end with what is missing. One retry at most.

| What comes back | What to do |
|---|---|
| No Metrikia tool is listed | The account is not connected. Say it, say how to connect it, and stop there: no figure, no advice, no other way to get the data, no agent announced. Claude Code: `/plugin` to enable metrikia, `/reload-plugins`, then `/mcp` to sign in. claude.ai and the Claude app: Customize, Connectors, Add, Add custom connector, `https://mcp.metrikia.io/api/v1/mcp`, then Connect |
| Sign-in required | The user signs in again: `/mcp` in Claude Code, Customize then Connectors on claude.ai |
| Sign-in refused | The user checks which Metrikia account the browser is signed in to, and tries once more. Refused again: support@metrikia.io, with the message as it reads |
| `Rate limit reached (...). Retry in N seconds.` | Wait that long and retry once. A second refusal: go on with the read tools |
| Today's budget of the agents is used | Give the time they come back, as the message says it. Go on with the read tools |
| The owner turned off the AI agents | An owner can turn them back on in Settings, AI features. Go on with the read tools |
| The agent is not available for this account | Treat it as not listed |
| Temporarily unavailable, or an empty answer | Retry once a little later, then go on with the read tools |
| A request flagged for verification | Say the question again in plain words, without quoted text |
| `access_denied` | The role of the user, or a feature that is off, closes it. Give the reason the tool returned, and never rebuild the figure another way |
| `invalid_id` or `not_found` | The id comes from `list_campaigns`, or from a row of `get_ads_performance` with `linked` true. An id of the ad platform is not accepted |
| `invalid_date_range` | Write the dates as `YYYY-MM-DD`, the first one not after the second |
| `invalid_status`, `invalid_level`, `invalid_comparison` or another `invalid_` error with `acceptedValues` | Use one of the accepted values the answer gives, never an approximation |
| `invalid_argument`, `invalid_period` | The message says what is accepted |
| `available` false, with a `reason` | The source the tool reads is not connected or not read yet: say it, and never write 0 |
| A write tool fails | The connection may not hold the write permission: the user connects again and accepts it |
| An empty list | Check the dates, then `get_sync_status`. An empty result is not a zero |

## When a client of an agency is refused

Say it for that client, never leave it out, and go on with the others unless the row says to stop.

| What comes back | What to do |
|---|---|
| `Naming a client account is reserved to ...` | This connection opens no client account. Stop, and give the agency mode guide: https://metrikia.io/en/guides/agency-mode-follow-client-accounts, in French https://metrikia.io/guides/mode-agence-suivre-comptes-clients |
| `This AI no longer has access to the client accounts ...` | Stop reading clients. The user connects the AI again from the agency's account, with the code of their authenticator app: it opens the clients for 7 days |
| `Turn on two-factor authentication ...` | Stop. The user turns it on in the security settings of their Metrikia account, then connects the AI again |
| `The account of your agency is no longer active ...` | No client opens. Stop, and say it |
| `No client of your agency matches this slug or id ...` | Look for the client again with `list_clients`. Not listed: its link has ended or its account is closed |
| `This account is no longer active`, its trial is over, or it has no active subscription | That client is closed, or waits for a payment from its owner. Make no other call on it |
| `This argument is not read` | The client goes in the argument named `tenant`, spelled exactly so |
