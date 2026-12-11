// SPDX-License-Identifier: MIT
// Synthetic pin-selection tests, no SDK imports. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {SDK, loadSdkManifest} from './sdk.mjs';

test('default SDK can be selected by its complete independently supplied file-map digest', async () => {
  const filename = new URL('./sdk-files.json', import.meta.url);
  const bytes = await fs.readFile(filename);
  const digest = createHash('sha256').update(bytes).digest('hex');
  const selected = await loadSdkManifest(filename.pathname, digest);
  assert.deepEqual(selected.sdk, SDK);
  assert.equal(selected.manifestSha256, digest);
});

test('absent and wrong manifest pins fail before any SDK code is imported', async () => {
  const filename = new URL('./sdk-files.json', import.meta.url).pathname;
  await assert.rejects(loadSdkManifest(filename), /independent SHA256/);
  await assert.rejects(loadSdkManifest(filename, '0'.repeat(64)), /mismatch/);
});

test('empty maps, missing runtime, malformed identities and traversal pins are refused', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-sdk-selection-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  const filename = path.join(dir, 'sdk.json');
  const variants = [
    {...SDK, files: {}},
    {...SDK, archiveSha256: ''},
    {...SDK, version: ''},
    {...SDK, files: {...SDK.files, '../outside': 'a'.repeat(64)}},
    {...SDK, files: {...SDK.files, 'dist/node.mjs': 'invalid'}},
  ];
  for (const value of variants) {
    const bytes = JSON.stringify(value);
    await fs.writeFile(filename, bytes);
    const digest = createHash('sha256').update(bytes).digest('hex');
    await assert.rejects(loadSdkManifest(filename, digest));
  }
});

test('manifest symlinks are refused even with matching bytes', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-sdk-symlink-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  const filename = path.join(dir, 'sdk.json');
  const link = path.join(dir, 'link.json');
  const bytes = JSON.stringify(SDK);
  await fs.writeFile(filename, bytes);
  await fs.symlink(filename, link);
  const digest = createHash('sha256').update(bytes).digest('hex');
  await assert.rejects(loadSdkManifest(link, digest), /canonical/);
});
