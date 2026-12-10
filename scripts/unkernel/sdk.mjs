// SPDX-License-Identifier: MIT
// Hash map from the accepted pinned SDK extraction. Assisted-by: Briar.
import fs from 'node:fs/promises';
import path from 'node:path';
import {imageSha256} from './hash.mjs';
export const SDK = JSON.parse(await fs.readFile(new URL('./sdk-files.json', import.meta.url), 'utf8'));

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
