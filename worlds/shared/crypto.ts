// WebCrypto helpers that behave the same in the browser and in Node.
const encoder = new TextEncoder();
const algorithm = { name: 'ECDSA', namedCurve: 'P-256' } as const;
const signing = { name: 'ECDSA', hash: 'SHA-256' } as const;

export const utf8 = (text: string) => encoder.encode(text) as Uint8Array<ArrayBuffer>;
export function toBase64Url(bytes: ArrayBuffer | Uint8Array): string {
  let text = '';
  for (const byte of new Uint8Array(bytes as ArrayBuffer)) text += String.fromCharCode(byte);
  return btoa(text).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
}
export function fromBase64Url(text: string): Uint8Array<ArrayBuffer> {
  const raw = atob(text.replaceAll('-', '+').replaceAll('_', '/'));
  return Uint8Array.from(raw, (char) => char.charCodeAt(0)) as Uint8Array<ArrayBuffer>;
}
export const randomId = (bytes = 16) => toBase64Url(crypto.getRandomValues(new Uint8Array(bytes)));

/** The private key cannot be exported, so it never leaves the device. */
export const createDeviceKey = () => crypto.subtle.generateKey(algorithm, false, ['sign', 'verify']);
export const exportPublicKey = async (key: CryptoKey) => toBase64Url(await crypto.subtle.exportKey('raw', key));
export const sign = async (key: CryptoKey, text: string) =>
  toBase64Url(await crypto.subtle.sign(signing, key, utf8(text)));
export async function verify(publicKey: string, text: string, signature: string): Promise<boolean> {
  try {
    const key = await crypto.subtle.importKey('raw', fromBase64Url(publicKey), algorithm, false, ['verify']);
    return await crypto.subtle.verify(signing, key, fromBase64Url(signature), utf8(text));
  } catch { return false; }
}

export const sha256 = async (text: string) => toBase64Url(await crypto.subtle.digest('SHA-256', utf8(text)));
const hmacKey = (secret: string) =>
  crypto.subtle.importKey('raw', utf8(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign', 'verify']);

/** Proves the device read the pairing code, without sending the code to the server. */
const pairingText = (request: { deviceId: string; publicKey: string; name: string; passkey?: unknown }) =>
  JSON.stringify([request.deviceId, request.publicKey, request.name, request.passkey ?? null]);
export const pairingProof = async (secret: string, request: Parameters<typeof pairingText>[0]) =>
  toBase64Url(await crypto.subtle.sign('HMAC', await hmacKey(secret), utf8(pairingText(request))));
export async function checkPairingProof(secret: string, request: Parameters<typeof pairingText>[0] & { proof: string }) {
  try {
    return await crypto.subtle.verify('HMAC', await hmacKey(secret), fromBase64Url(request.proof), utf8(pairingText(request)));
  } catch { return false; }
}
export const passkeyChallenge = (secret: string) => sha256(`passkey:${secret}`);

export const sessionText = (deviceId: string, nonce: string, origin: string) =>
  `worlds session\n${origin}\n${deviceId}\n${nonce}`;
