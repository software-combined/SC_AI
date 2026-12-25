import { verifyAuthenticationResponse, verifyRegistrationResponse, type AuthenticationResponseJSON, type RegistrationResponseJSON } from '@simplewebauthn/server';
import { checkPairingProof, fromBase64Url, passkeyChallenge, randomId, sha256, toBase64Url, verify } from '../shared/crypto.ts';
import { COMMAND_MAX_AGE, PRESENCE_WINDOW, type Command, type DeviceSummary, type KnownDevice, type PairRequest, type PairResult, type SignedCommand } from '../shared/protocol.ts';
import type { Store } from './store.ts';

interface Device extends KnownDevice {
  pairedAt: number;
  passkey?: { id: string; publicKey: string; counter: number };
}
type Checked = { ok: true; command: Command; device: Device; present: boolean } | { ok: false; id: string; reason: string };
const PAIRING_TIME = 10 * 60_000;

/** Decides which devices may command this computer. The server is never trusted to do that. */
export function createTrust(store: Store, serverUrl: string, now = Date.now) {
  let devices = store.read<Device[]>('devices.json', []);
  let pairing: { secret: string; until: number; tries: number } | null = null;
  const presentAt = new Map<string, number>();
  const { origin, hostname } = new URL(serverUrl);
  const save = () => store.write('devices.json', devices);

  async function readPasskey(registration: unknown, secret: string): Promise<Device['passkey']> {
    const result = await verifyRegistrationResponse({
      response: registration as RegistrationResponseJSON, expectedChallenge: await passkeyChallenge(secret),
      expectedOrigin: origin, expectedRPID: hostname, requireUserVerification: true,
    });
    if (!result.verified) throw new Error('The passkey could not be checked.');
    const { id, publicKey, counter } = result.registrationInfo.credential;
    return { id, publicKey: toBase64Url(publicKey), counter };
  }

  async function checkPresence(device: Device, body: string, presence: unknown): Promise<boolean> {
    if (!device.passkey) return false;
    try {
      const result = await verifyAuthenticationResponse({
        response: presence as AuthenticationResponseJSON, expectedChallenge: await sha256(body),
        expectedOrigin: origin, expectedRPID: hostname, requireUserVerification: true,
        credential: { ...device.passkey, publicKey: fromBase64Url(device.passkey.publicKey) },
      });
      if (!result.verified) return false;
      device.passkey.counter = result.authenticationInfo.newCounter;
      save();
      return true;
    } catch { return false; }
  }

  return {
    known: (): KnownDevice[] => devices.map(({ id, publicKey, name }) => ({ id, publicKey, name })),
    summaries: (): DeviceSummary[] => devices.map(({ id, name, pairedAt, passkey }) => ({ id, name, pairedAt, canConfirm: Boolean(passkey) })),
    /** A single-use link. The code sits after the #, which browsers never send to the server. */
    openPairing(): string {
      pairing = { secret: randomId(20), until: now() + PAIRING_TIME, tries: 0 };
      return `${origin}/#pair=${pairing.secret}`;
    },
    async pair(request: PairRequest): Promise<PairResult> {
      const current = pairing;
      const expired = { ok: false, message: 'This pairing link has expired. Run "npm run pair" on the computer for a new one.' };
      if (!current || now() > current.until) return expired;
      if (typeof request?.deviceId !== 'string' || typeof request.publicKey !== 'string' || typeof request.name !== 'string') return expired;
      if (!await checkPairingProof(current.secret, request)) {
        if (++current.tries >= 5) pairing = null;
        return { ok: false, message: 'That pairing link is not the current one. Scan the newest code.' };
      }
      if (pairing !== current) return expired;
      pairing = null;
      let passkey: Device['passkey'];
      try { if (request.passkey) passkey = await readPasskey(request.passkey, current.secret); }
      catch { return { ok: false, message: 'The fingerprint or face check could not be verified. Pair again.' }; }
      const device: Device = { id: request.deviceId, publicKey: request.publicKey, name: request.name.slice(0, 60), pairedAt: now(), ...(passkey ? { passkey } : {}) };
      devices = [...devices.filter(({ id }) => id !== device.id), device];
      if (passkey) presentAt.set(device.id, now());
      save();
      return { ok: true, message: 'Paired.' };
    },
    remove(id: string): boolean {
      const before = devices.length;
      devices = devices.filter((device) => device.id !== id);
      presentAt.delete(id);
      save();
      return devices.length < before;
    },
    async check(signed: SignedCommand): Promise<Checked> {
      let command: Command;
      try { command = JSON.parse(signed.body) as Command; } catch { return { ok: false, id: '', reason: 'The command could not be read.' }; }
      const fail = (reason: string): Checked => ({ ok: false, id: String(command?.id ?? ''), reason });
      const device = devices.find(({ id }) => id === signed.deviceId);
      if (!device || typeof command?.id !== 'string' || !await verify(device.publicKey, signed.body, signed.signature)) {
        return fail('This device is not paired with the computer.');
      }
      if (typeof command.at !== 'number' || Math.abs(now() - command.at) > COMMAND_MAX_AGE) return fail('That command is too old to run.');
      if (signed.presence && await checkPresence(device, signed.body, signed.presence)) presentAt.set(device.id, now());
      return { ok: true, command, device, present: now() - (presentAt.get(device.id) ?? -Infinity) < PRESENCE_WINDOW };
    },
  };
}
export type Trust = ReturnType<typeof createTrust>;
