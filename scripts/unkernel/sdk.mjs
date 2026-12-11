// SPDX-License-Identifier: MIT
// Hash map from the accepted pinned SDK extraction. Assisted-by: Briar.
import fs from 'node:fs/promises';
import path from 'node:path';
import {imageSha256} from './hash.mjs';
import {createHash} from 'node:crypto';
export const SDK = JSON.parse(await fs.readFile(new URL('./sdk-files.json', import.meta.url), 'utf8'));

// Select data by an independently supplied digest, never by an untrusted version
// label alone. This verifies a pin; it does not authorise executing a new SDK.
export async function loadSdkManifest(filename, expectedSha256) {
  if (!/^[a-f0-9]{64}$/.test(expectedSha256 || ''))
    throw new Error('SDK manifest requires an independent SHA256 pin');
  const resolved = path.resolve(filename);
  if (!(await fs.lstat(resolved)).isFile() || await fs.realpath(resolved) !== resolved)
    throw new Error('SDK manifest must be a canonical regular file');
  const bytes = await fs.readFile(resolved);
  const sha256 = createHash('sha256').update(bytes).digest('hex');
  if (sha256 !== expectedSha256) throw new Error('SDK manifest SHA256 mismatch');
  const sdk = JSON.parse(bytes.toString('utf8'));
  if (!/^[0-9][A-Za-z0-9.+-]*$/.test(sdk.version || '') ||
      !/^[a-f0-9]{64}$/.test(sdk.archiveSha256 || '') ||
      !sdk.files || typeof sdk.files !== 'object' || Array.isArray(sdk.files))
    throw new Error('Invalid SDK identity/file map');
  for (const required of ['dist/node.mjs', 'dist/unkernel.wasm', 'LICENSE'])
    if (!Object.hasOwn(sdk.files, required)) throw new Error('Incomplete SDK file map');
  for (const [relative, hash] of Object.entries(sdk.files)) {
    if (path.isAbsolute(relative) || relative.split('/').some(p => !p || p === '.' || p === '..') ||
        !/^[a-f0-9]{64}$/.test(hash)) throw new Error('Invalid SDK file pin');
  }
  return {sdk, manifestSha256: sha256};
}

export async function sdkSourceFile(root, relative) {
  const parts = relative.split('/');
  if (parts.some(part => !part || part === '.' || part === '..') || path.isAbsolute(relative))
    throw new Error('Invalid SDK asset path');
  let current = root;
  if (!(await fs.lstat(current)).isDirectory() || await fs.realpath(current) !== path.resolve(current))
    throw new Error('SDK root must be a real canonical directory');
  for (const [index, part] of parts.entries()) {
    current = path.join(current, part);
    const info = await fs.lstat(current);
    if (info.isSymbolicLink() || (index === parts.length - 1 ? !info.isFile() : !info.isDirectory()))
      throw new Error(`SDK asset must not traverse symlinks: ${relative}`);
  }
  return current;
}

export async function verifySdkPackage(packageRoot, sdk = SDK) {
  for (const [relative, expected] of Object.entries(sdk.files)) {
    const source = await sdkSourceFile(packageRoot, relative);
    if (!/^[a-f0-9]{64}$/.test(expected) || await imageSha256(source) !== expected)
      throw new Error(`SDK asset hash mismatch: ${relative}`);
  }
  return Object.keys(sdk.files).length;
}

export async function verifySdkEntry(entry, sdk = SDK) {
  const packageRoot = path.resolve(path.dirname(entry), '..');
  const canonicalEntry = await sdkSourceFile(packageRoot, 'dist/node.mjs');
  if (path.resolve(entry) !== canonicalEntry)
    throw new Error('SDK entry must be the verified package dist/node.mjs');
  const sdkAssetCount = await verifySdkPackage(packageRoot, sdk);
  return {entry: canonicalEntry, sdkAssetCount};
}
