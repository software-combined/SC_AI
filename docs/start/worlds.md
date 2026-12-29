# Worlds

Worlds is a small 3D office that you open on your phone. Your Codex and Claude agents are
characters in it. Pick one, give it a job, watch it work and answer its questions. The work
itself happens on this computer, and a server links it to your phone. Routing does not need it. It is not installed
unless you ask, and it stays off until you turn it on. Read
[before you use it](../../worlds/README.md#before-you-use-it) first: its agents have full
access to your files, apps and accounts.

You need a Worlds server and its access token, and Codex or Claude Code installed and signed in.
Worlds uses their command-line versions, not the desktop apps. **Services** names the one it
cannot find.

**For now, each computer needs its own server.** If two computers use the same one, they keep
disconnecting each other, commands go unanswered and paired phones lose their pairing.

## Set it up

1. Open **Services** and choose **Install**. It downloads about 200 MB and uses about 700 MB.
   The first-time installer also offers it, unticked.
2. Choose **Set up**. Enter the server address and access token, then
   [choose a folder](#choose-the-folder) for your agents.
3. Choose **Turn on** and read what the agents can reach. Worlds then also starts when you sign in.
4. When the page says **On**, choose **Pair a device** and scan the code with your phone.
5. Your phone opens Worlds. Tap Mira (Codex) or Theo (Claude) and say what you need. You do not
   start a chat in Codex or Claude, and the work shows in Worlds, not in those apps.

## Choose the folder

Choose one project folder, such as a Git repository. Agents start there, follow its instructions
and treat everything inside it as part of the job. A folder that holds several projects also works.
Then name the project in each job you give. The folder is a starting point, not a limit: agents
can still reach the rest of the computer.

## Manage Worlds

| Button | What it does |
|---|---|
| **Turn off** | Stops the agents now and at future sign-ins. Your set-up and paired devices stay. |
| **Devices** | Lists paired devices and removes one, so it can no longer direct your agents. |
| **Change set-up** | Changes the project folder, or the server and its token. |
| **Update** | Appears when Softcom AI includes a newer Worlds. Agents stop and Worlds starts again. |
| **Remove** | Stops the agents and deletes the program files. Your projects, set-up and paired devices stay. |

Turn Worlds off before you change or remove a Codex or Claude connection in Harnesses,
because its agents use the same programs.

**Quit** closes the app and leaves Worlds running, as it does for routing. An update of
Softcom AI does not stop your agents. Removing Softcom AI removes Worlds as well.
