import type { WorldEvent, WorldState } from './state.ts';

/** What a person can ask for. The device signs the whole command; the connector checks the signature. */
export type CommandBody =
  | { type: 'send'; agentId: string; text: string }
  | { type: 'answer'; agentId: string; needId: string; choice: string; text?: string }
  | { type: 'stop'; agentId: string | null }
  | { type: 'device.remove'; deviceId: string };
export type Command = CommandBody & { id: string; at: number };

export interface SignedCommand {
  deviceId: string;
  /** The exact JSON text that was signed. */
  body: string;
  signature: string;
  /** A fingerprint or face check over this command, when one is needed. */
  presence?: unknown;
}

export type AckCode = 'done' | 'verify' | 'gone' | 'refused' | 'invalid' | 'offline';
export interface Ack { commandId: string; code: AckCode; message: string }

export interface PairRequest {
  deviceId: string;
  publicKey: string;
  name: string;
  proof: string;
  /** Passkey registration, when the device has a fingerprint or face sensor. */
  passkey?: unknown;
}
export interface PairResult { ok: boolean; message: string }
export interface KnownDevice { id: string; publicKey: string; name: string }
export interface DeviceSummary { id: string; name: string; pairedAt: number; canConfirm: boolean }

export type FromConnector =
  | { t: 'hello'; name: string; state: WorldState; devices: KnownDevice[]; summaries: DeviceSummary[] }
  | { t: 'event'; event: WorldEvent }
  | { t: 'ack'; deviceId: string; ack: Ack }
  | { t: 'devices'; devices: KnownDevice[]; summaries: DeviceSummary[] }
  | { t: 'pair.result'; requestId: string; result: PairResult };
export type ToConnector =
  | { t: 'command'; command: SignedCommand }
  | { t: 'pair'; requestId: string; request: PairRequest };

export type ToDevice =
  | { t: 'snapshot'; online: boolean; lastSeen: number | null; machine: string | null;
      state: WorldState | null; devices: DeviceSummary[]; voice: boolean }
  | { t: 'event'; event: WorldEvent }
  | { t: 'ack'; ack: Ack }
  | { t: 'devices'; devices: DeviceSummary[] };
export type FromDevice = { t: 'command'; command: SignedCommand };

export const PRESENCE_WINDOW = 15 * 60_000;
export const COMMAND_MAX_AGE = 24 * 3600_000;
