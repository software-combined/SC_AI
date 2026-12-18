# Codex chat spend

Open **Chat spend** in a local Codex conversation to see the OpenRouter
charges Softcom Router has recorded or recovered. The amount updates while the tab is open.
The panel separates reported charges from requests whose dollar cost is unknown.

## Open Chat spend

1. Open a local chat in Codex desktop.
2. In the right pane, select **New tab → More tools → Plugins and MCPs → Chat spend**.
3. Keep the tab open beside the conversation. When you switch chats, open
   its **Chat spend** tab to see that chat’s amount.

The plugin needs a Router release with chat spend tracking. If it is missing
from the menu after installation, quit and reopen Codex, then try a local chat.

## What the amount covers

The dollar total adds the `usage.cost` values OpenRouter reports for dispatched
requests, including charged retries and compaction requests. A reported zero is
zero; a missing cost stays unknown. The model chart divides only this reported
total. Its model names come from the charged responses.

The effort breakdown shows the effort requested for each charged attempt and
the reported amount. It does not claim that an effort setting has a fixed price
or that a provider used exactly the requested amount of reasoning. The panel
lists each linked subagent's direct charges and models separately. Those
charges are already included in the chat total.

The panel organizes details into four tabs: **Models** (reported OpenRouter
cost by serving model), **Calls** (calls by source, requested model and
requested reasoning level), **Agents** (linked subagents when present), and
**Notes** (recovered history and how totals work). ChatGPT plan usage stays
separate from paid spend. When saved token counts and a known model price are
available, a crossed-out amount gives the estimated API equivalent and adds
nothing to paid spend. Calls with no price data stay out of the total and
appear in the top notice banner. Because call counts include retries and agent
work, human prompt counts stay unavailable.

## Recover charges for older chats

Chat spend checks retained local Codex usage records for active and archived
chats. It uses saved OpenRouter generation IDs to match exact charges that the
recovery command has collected. It also links subagents when saved metadata
identifies their parent. OpenRouter charges that may duplicate older Router
entries appear separately so they cannot inflate the reported total.

Run the following from the active Router release using its Python 3.14 runtime
and normal Router home:

```text
python -m ai_router.spend_recovery --all
```

Use `--thread <chat-id>` instead of `--all` to recover one chat and its linked
subagents. Use `--limit` for a smaller batch. The command uses Router's existing
OpenRouter credential and fetches billing metadata by generation ID. It never
sends prompts or starts model requests. Recovery saves validated amounts locally
and skips known charges on later runs. Reopen Chat spend or wait for its next
refresh to see the results.

Some old chats retain only a cumulative token count, and some generations may
no longer be available to the installed OpenRouter credential. The panel shows
where it lacks enough evidence. It cannot infer an exact charge from a token
count or recover activity for which no local chat link survives.

Sources: [OpenRouter generation metadata](https://openrouter.ai/skills/openrouter-generations),
[OpenAI API pricing](https://developers.openai.com/api/docs/pricing), and
[Codex with your ChatGPT plan](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan).
