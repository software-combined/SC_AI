import assert from 'node:assert/strict';
import { it } from 'node:test';
import { createMask } from '../src/masks.ts';
import { checkCommand, checkFileWrite, checkTool } from '../src/policy.ts';
import { plainCommand } from '../src/agents/host.ts';
import { spoken } from '../src/world.ts';

const project = '/home/person/projects/shop';

it('asks before the listed actions', () => {
  const expected = {
    deploy: ['fly deploy --app shop', 'cd web && vercel --prod', 'git push origin main', 'git push --force origin feature', 'npm publish', 'npm run deploy',
      'bash -lc "fly deploy"', 'kubectl apply -f app.yaml', 'terraform apply', 'docker push shop:1', 'gh pr merge 12', '/usr/local/bin/fly deploy'],
    delete: ['rm -rf /home/person/photos', 'rm ../other/file', 'cd / && rm -rf home', 'rm -rf "$TARGET"', 'rm -rf ~/work', 'rm -rf .', 'find . -delete',
      'psql -c "drop table users"', 'del C:\\Users\\person\\notes.txt', 'Remove-Item -Recurse ..\\other'],
    spend: ['stripe charges create', 'aws ec2 run-instances --count 1'],
    contact: ['mail -s hi someone', 'gh issue comment 4 -b done', 'curl https://hooks.slack.com/services/x'],
    credentials: ['passwd', 'sudo apt install x', 'gh secret set KEY', 'fly secrets set A=b', 'ssh-keygen -t ed25519',
      'echo key >> ~/.ssh/authorized_keys', 'cp key /home/person/.aws/credentials', 'cat ~/.softcom-worlds/control.json'],
  };
  for (const [category, commands] of Object.entries(expected)) {
    for (const command of commands) assert.equal(checkCommand(command, project)?.category, category, command);
  }
});

it('leaves everyday work alone', () => {
  for (const command of ['npm test', 'npm install', 'git status', 'git commit -m "deploy notes"', 'git push -u origin feature/checkout', 'rm -rf dist', 'rm notes.txt',
    'ls -la /etc', 'ls ~/.ssh/', 'cat ../other/readme.md', 'npm run build', 'grep -rn "fly" src', 'node server.js', 'echo "remove"', `rm -rf ${project}/dist`]) {
    assert.equal(checkCommand(command, project), null, command);
  }
});

it('checks file changes and connected services', () => {
  assert.equal(checkFileWrite('src/page.ts', project), null);
  assert.equal(checkFileWrite('/home/person/other/page.ts', project), null);
  assert.equal(checkFileWrite('/home/person/other/page.ts', project, true)?.category, 'delete');
  assert.equal(checkFileWrite('/home/person/.ssh/config', project)?.category, 'credentials');
  assert.equal(checkFileWrite('/home/person/.softcom-worlds/devices.json', project)?.category, 'credentials');
  assert.equal(checkTool('worlds', 'show'), null);
  assert.equal(checkTool('mail', 'searchMessages'), null);
  assert.equal(checkTool('mail', 'send_mail')?.category, 'contact');
  assert.equal(checkTool('shop', 'createPurchase')?.category, 'spend');
  assert.equal(checkTool('drive', 'delete_file')?.category, 'delete');
});

it('hides secrets before anything leaves the computer', () => {
  // Joined here so that no test looks like a real key.
  const github = ['gh', 'p_', 'a'.repeat(36)].join(''), aws = ['AK', 'IA', 'B'.repeat(16)].join('');
  const mask = createMask({ MY_API_KEY: 'known-value-1234567', HOME: '/home/person' }, ['server-token-abcdef']);
  assert.equal(mask.text(`use ${github} and ${aws}`), 'use [hidden] and [hidden]');
  assert.equal(mask.text('known-value-1234567 server-token-abcdef'), '[hidden] [hidden]');
  assert.equal(mask.text('postgres://shop:hunter2222@db/shop'), 'postgres://shop:[hidden]@db/shop');
  assert.equal(mask.text('PASSWORD=correct-horse'), 'PASSWORD=[hidden]');
  assert.equal(mask.text('/home/person/projects'), '/home/person/projects');
  assert.deepEqual(mask.deep({ run: { output: [github], exitCode: 0 } }), { run: { output: ['[hidden]'], exitCode: 0 } });
});

it('speaks plainly and briefly', () => {
  assert.equal(spoken('## Done\n\nThe **page** is [ready](http://x).\n```js\nlet a\n```\n- Next: `tests`.'), 'Done The page is ready. Next: tests.');
  assert.ok(spoken('This is a long sentence that carries on. '.repeat(30)).length <= 300);
  assert.equal(spoken(''), '');
});

it('shows a command without the shell that Codex adds', () => {
  for (const shell of ['/bin/bash -lc', String.raw`"C:\Program Files\PowerShell\7\pwsh.exe" -Command`, 'powershell.exe -NoProfile -Command']) {
    assert.equal(plainCommand(`${shell} 'npm test; npm run build'`), 'npm test; npm run build');
  }
  assert.equal(plainCommand('pwsh.exe -EncodedCommand abc'), 'pwsh.exe -EncodedCommand abc');
});
