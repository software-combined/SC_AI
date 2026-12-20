# Agents

| Plugin | Skills |
| --- | --- |
| `scg-agent-factory` | [AI Agent Factory Method](scg-agent-factory/skills/ai-agent-factory-method/SKILL.md) |
| `scg-subagents` | [Choose models and coordinate subagents](scg-subagents/skills/optimal-subagents/SKILL.md), [router workers](scg-subagents/skills/router-workers/SKILL.md) |

The project manager only coordinates and is the human's single contact.
Existing owners keep their work. Assign a persistent specialist for continuing
work in an unowned area or a temporary worker for a one-off task. If nobody
can accept the task, the manager reports the hold. Specialists coordinate
directly on one small team board.
Their chats and shared state continue across outcomes and project types.
The factory is self-contained and uses the host's subagent tools directly.
The separate Subagents plugin provides model-selection and delegation guidance
for tasks that request it.

Factory includes a [project progress template](scg-agent-factory/skills/ai-agent-factory-method/references/status-view.md).
It keeps human questions separate from team work and hides technical detail
until needed. Its offline HTML page also works with existing project owners;
using the template does not create a Factory team.

Assess delivery from time to first verified result, rework and human
interventions in existing records. The optional read-only
[diagnostic script](scg-agent-factory/skills/ai-agent-factory-method/scripts/factory_eval.py)
summarises local Codex activity by chat title. Its counts cannot establish
assignment dates, elapsed waiting time or delivery.

Department briefs live in the same plugin and appear under
[sales](../sales/README.md), [finance](../finance/README.md),
[operations](../operations/README.md), [customer success](../customer-success/README.md)
and [support](../support/README.md).

[All domains](../README.md)
