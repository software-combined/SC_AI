import os from 'node:os';
import path from 'node:path';

// The product's names, and the names it gives its folders and environment variables.
export const PRODUCT = 'Worlds';
export const CLIENT = { name: 'softcom_worlds', title: PRODUCT, version: '0.2.0' };
/** The tool server's name inside Codex and Claude Code. */
export const TOOLS = 'worlds';
export const FOLDER = '.softcom-worlds';
export const FIRST_PROJECT = path.join('worlds-projects', 'first-project');
/** Marks every program an agent starts, so stray background programs can still be found. */
export const RUN_MARKER = 'WORLDS_RUN';
export const TOOLS_TOKEN = 'WORLDS_TOOLS';
export const home = () => process.env.WORLDS_HOME ?? path.join(os.homedir(), FOLDER);
export const rootAllowed = () => Boolean(process.env.WORLDS_ALLOW_ROOT);
