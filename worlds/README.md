# Worlds connector

Worlds is the 3D workplace layer of Softcom AI. This connector runs Codex and Claude agents on your computer and links
them to a server, so you can see, direct and unblock them from a phone or another device. It is an early version.

It is an optional service of the Softcom AI app. Install it, turn it on and off, pair devices and remove it on the app's
[**Services** page](../docs/start/desktop-menu.md#optional-worlds-service). It is not installed unless you choose it.

It is a separate program. It does not use Router, change Router's settings or run inside it, and either one can stop or
update without affecting the other. It needs no desktop app, so it can also run on a cloud machine.

## How it works

```
paired device  <->  server  <->  connector (this computer)  <->  Codex App Server, Claude Agent SDK
```

- **It dials out.** The connector opens no port to the network. Its two local services listen on this computer only and need a token.
- **It decides who may give orders.** Each device pairs with a single-use link shown on this computer. The device signs every
  command, and the connector checks the signature itself. A server cannot create a command.
- **The server sees what you see.** Agent messages, code and screens pass through it, with known secrets masked first.
  Use a server you control. Its address must start with `https://`, unless it runs on this computer.
- **Stop ends processes.** Stopping an agent ends its program and the programs under it, then checks they are gone. On Linux
  it also finds programs that moved to the background, unless they cleared their environment. On macOS and Windows a
  program that moved to the background can keep running, so check for it yourself.
- **Lost connections are safe.** Agents keep working, and a command sent twice runs once.
- **No telemetry.** It contacts only the server you set. Codex and Claude Code contact their own services as usual.

## Before you use it

Agents run as you, with full access to everything your account can read and change. The connector pauses a short list of
actions until you approve them: releasing to production, deleting outside the project, spending money, contacting people
outside, and changing passwords, keys or access. Approval needs a fingerprint or face check from the last 15 minutes.

This is a safeguard, not a wall. The connector recognises these actions by how a command or tool name looks
([`src/policy.ts`](src/policy.ts)), so an agent could reach the same result in a way it does not recognise, such as inside
a script it wrote. Keep a backup that this computer cannot delete, and do not run the connector as an administrator.

## Run it without the app

You need Node 22.18 or later, `codex` and `claude` installed and signed in, and a server that speaks the messages in
[`shared/protocol.ts`](shared/protocol.ts). This repository does not include a server.

```sh
cd worlds
npm ci
npm run setup -- --server https://your-server.example --project /path/to/a/project
npm start
```

The server needs the same token as this computer. `node src/cli.ts token` writes it without a line break, for piping
straight into a secret store. Never paste it into a chat or a file. If the server already has a token, add `--token-stdin`
to setup and pipe the token in.

For now, give each computer its own server and token. A server works with one connector at a time: two on the same server
keep replacing each other, commands go unanswered and paired devices lose their pairing.

| Command | What it does |
| --- | --- |
| `npm start` | Starts the connector. Ctrl+C stops it and every agent. |
| `npm run status` | Prints its state as JSON, so another app can manage it. |
| `npm run pair` | Shows a code that pairs one device, once, within 10 minutes. |
| `npm run devices` | Lists paired devices. Add `-- --remove <id>` to remove one. |
| `npm run stop-agents` | Ends every agent and its programs, as described above. |

Settings, paired devices and a record of commands stay in `~/.softcom-worlds`, readable only by you.

## Work on it

| Path | Holds |
| --- | --- |
| `src/names.ts` | The product, folder and environment variable names the connector uses |
| `src/agents/` | One file per agent program |
| `src/world.ts` | Agent state, approvals and commands |
| `src/trust.ts` | Pairing, signatures and fingerprint or face checks |
| `shared/` | The events and commands the server and devices also use |

```sh
npm run typecheck
npm test              # rules, masking, pairing and commands
npm run test:agents   # the real Codex and Claude programs, with a scripted model and no network
```

This folder is under the repository's [Apache License 2.0](../LICENSE). `npm ci` downloads its dependencies, which keep
their own terms. The Claude Agent SDK is covered by Anthropic's terms, and each person signs in to Codex and Claude Code
with their own account.
