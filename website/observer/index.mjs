// Lambda behind a private-token HTTPS endpoint. It can only read run records.
import { createHash, timingSafeEqual } from 'node:crypto';
import { GetObjectCommand, ListObjectsV2Command, S3Client } from '@aws-sdk/client-s3';
import { GetSecretValueCommand, SecretsManagerClient } from '@aws-sdk/client-secrets-manager';
import { createHandler } from './handler.mjs';
import { startedAt } from './observations.mjs';

const { RECORDS_BUCKET: Bucket, TOKEN_SECRET_ARN: SecretId } = process.env;
const TOKEN_LIFE = 5 * 60 * 1000;
const READS_AT_ONCE = 50;
const s3 = new S3Client({});
const secrets = new SecretsManagerClient({});
let token;

async function authorised(header) {
  if (!token || Date.now() > token.expires) {
    const { SecretString } = await secrets.send(new GetSecretValueCommand({ SecretId }));
    token = { value: JSON.parse(SecretString).token, expires: Date.now() + TOKEN_LIFE };
  }
  const digest = (text) => createHash('sha256').update(text).digest();
  return timingSafeEqual(digest(header ?? ''), digest(`Bearer ${token.value}`));
}

let active = 0;
const waiting = [];
async function limited(work) {
  if (active >= READS_AT_ONCE) await new Promise((resolve) => waiting.push(resolve));
  else active += 1;
  try {
    return await work();
  } finally {
    const next = waiting.shift();
    if (next) next();
    else active -= 1;
  }
}

const store = {
  async keys(from, to) {
    const keys = [];
    // Keys sort by start time, so listing can begin just before the window.
    let StartAfter = `runs/${new Date(from).toISOString().slice(0, 10)}`;
    let ContinuationToken;
    do {
      const page = await s3.send(new ListObjectsV2Command({ Bucket, Prefix: 'runs/', StartAfter, ContinuationToken }));
      keys.push(...(page.Contents ?? []).map(({ Key }) => Key));
      ContinuationToken = page.NextContinuationToken;
    } while (ContinuationToken && startedAt(keys.at(-1)) < to);
    return keys.filter((key) => startedAt(key) >= from && startedAt(key) < to);
  },
  read: (Key) => limited(async () => {
    try {
      const { Body } = await s3.send(new GetObjectCommand({ Bucket, Key }));
      return JSON.parse(await Body.transformToString());
    } catch (error) {
      if (error.name === 'NoSuchKey') return null;
      throw error;
    }
  }),
};

export const handler = createHandler({ store, authorised });
