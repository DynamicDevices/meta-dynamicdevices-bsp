// SPDX-License-Identifier: MIT
// Synthetic pin-selection tests, no SDK imports. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {SDK, loadSdkManifest} from './sdk.mjs';

test('default SDK can be selected by its complete independently supplied file-map digest', async () => {
  const filename = new URL('./sdk-files.json', import.meta.url);
  const bytes = await fs.readFile(filename);
  const digest = createHash('sha256').update(bytes).digest('hex');
  const selected = await loadSdkManifest(fileURLToPath(filename), digest);
  assert.deepEqual(selected.sdk, SDK);
  assert.equal(selected.manifestSha256, digest);
});

test('absent and wrong manifest pins fail before any SDK code is imported', async () => {
  const filename = fileURLToPath(new URL('./sdk-files.json', import.meta.url));
  await assert.rejects(loadSdkManifest(filename), /independent SHA256/);
  await assert.rejects(loadSdkManifest(filename, '0'.repeat(64)), /mismatch/);
});

test('native CLI resolves its default SDK manifest from paths containing spaces and Unicode', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel SDK é-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  for (const name of ['test-guest.mjs', 'hash.mjs', 'sdk.mjs', 'sdk-files.json', 'profile-proof.mjs'])
    await fs.copyFile(new URL(name, import.meta.url), path.join(dir, name));
  await assert.rejects(promisify(execFile)(process.execPath, [path.join(dir, 'test-guest.mjs'),
    path.join(dir, 'absent-sdk.mjs'), path.join(dir, 'absent-image.ext4'), 'a'.repeat(64),
    path.join(dir, 'results')]), error => {
      assert.match(error.stderr, /absent-sdk/);
      assert.doesNotMatch(error.stderr, /%20|%C3|sdk-files\.json/);
      return true;
    });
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
