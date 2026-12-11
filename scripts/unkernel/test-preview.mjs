// SPDX-License-Identifier: MIT
// Host fixtures and ephemeral loopback HTTP checks; no real browser, SDK or guest.
// Assisted-by: Briar.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {get} from 'node:http';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {runInNewContext} from 'node:vm';
import {preparePreview, SDK} from './prepare-preview.mjs';
import {SDK_NODE_SHA256} from './test-guest.mjs';
import {createPreviewServer} from './serve-preview.mjs';

const hash = text => createHash('sha256').update(text).digest('hex');
const token = 'c'.repeat(64); // Synthetic fixture token only, never a deployment secret.
const run = promisify(execFile);
async function fixture(t) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-preview-'));
  t.after(() => fs.rm(root, {recursive: true, force: true}));
  const sdkPackage = path.join(root, 'package');
  await fs.mkdir(path.join(sdkPackage, 'dist'), {recursive: true});
  const files = {'dist/web.mjs': 'throw new Error("must never execute SDK during staging")', LICENSE: 'fixture licence'};
  for (const [file, contents] of Object.entries(files)) await fs.writeFile(path.join(sdkPackage, file), contents);
  const image = path.join(root, 'image.ext4');
  await fs.writeFile(image, 'fixture image');
  const sourceCheckout = path.join(root, 'source');
  await fs.mkdir(sourceCheckout);
  const git = (...args) => run(process.env.BRIAR_GIT || 'git', ['-C', sourceCheckout, ...args]);
  await git('init', '--quiet');
  await fs.writeFile(path.join(sourceCheckout, 'fixture'), 'fixture source');
  await git('add', 'fixture');
  await git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
    'commit', process.env.BRIAR_GIT ? '-S' : '--no-gpg-sign', '--quiet', '-m', 'Synthetic source fixture');
  const sourceCommit = (await git('rev-parse', 'HEAD')).stdout.trim();
  const sourceTree = (await git('rev-parse', 'HEAD^{tree}')).stdout.trim();
  return {sdkPackage, image, sourceCheckout, expectedHash: hash('fixture image'),
    buildReceipt: {schema: 1, sourceCommit, sourceTree,
      clean: true, imageSha256: hash('fixture image')}, destination: path.join(root, 'web'),
    sdk: {version: SDK.version, archiveSha256: SDK.archiveSha256,
      files: Object.fromEntries(Object.entries(files).map(([name, text]) => [name, hash(text)]))}};
}

test('all staged assets and licence are hashed, identity written last', async t => {
  const input = await fixture(t);
  const receipt = await preparePreview(input);
  assert.equal(receipt.imageSha256, input.expectedHash);
  assert.equal(receipt.sourceCommit, input.buildReceipt.sourceCommit);
  assert.equal(receipt.sourceTree, input.buildReceipt.sourceTree);
  assert.equal(receipt.buildReceiptSha256, hash(JSON.stringify(input.buildReceipt)));
  assert.equal(receipt.buildReceiptHashMode, 'json-stringify');
  assert.equal(receipt.artifacts['sdk/web.mjs'], input.sdk.files['dist/web.mjs']);
  assert.equal(await fs.readFile(path.join(input.destination, 'sdk/LICENSE'), 'utf8'), 'fixture licence');
  assert.deepEqual(JSON.parse(await fs.readFile(path.join(input.destination, 'artifact.json'))), receipt);
  const page = await fs.readFile(path.join(input.destination, 'index.html'), 'utf8');
  assert.doesNotMatch(page, /23:44|127\.0\.0\.1|\/srv\/|\/data_drive\//);
});

test('generic receipt hash ignores parsed whitespace but preserves property order', async t => {
  const input = await fixture(t);
  const first = await preparePreview(input);
  const whitespace = JSON.parse('\n  ' + JSON.stringify(input.buildReceipt, null, 2) + '\n');
  const second = await preparePreview({...input, buildReceipt: whitespace, destination: input.destination + '-whitespace'});
  assert.equal(first.buildReceiptSha256, second.buildReceiptSha256);
  const reordered = Object.fromEntries(Object.entries(input.buildReceipt).reverse());
  const third = await preparePreview({...input, buildReceipt: reordered, destination: input.destination + '-order'});
  assert.notEqual(first.buildReceiptSha256, third.buildReceiptSha256);
  assert.equal(third.buildReceiptSha256, hash(JSON.stringify(reordered)));
});

test('server and page reject absent, malformed and zero source trees before SDK import', async t => {
  const input = await fixture(t);
  const manifest = await preparePreview(input);
  const app = (await fs.readFile(new URL('./preview/app.mjs', import.meta.url), 'utf8'))
    .replace("import {checkProfileBinding, runProfileProof} from './profile-proof.mjs';", '');
  for (const sourceTree of [undefined, null, '0'.repeat(40), 'z'.repeat(40), 'a'.repeat(39)]) {
    const data = {...manifest, sourceTree};
    await fs.writeFile(path.join(input.destination, 'artifact.json'), JSON.stringify(data));
    await assert.rejects(createPreviewServer(input.destination, {sdk: input.sdk, token}), /invalid artifact manifest/);
    const nodes = new Map();
    const element = id => { if (!nodes.has(id)) nodes.set(id, {textContent: ''}); return nodes.get(id); };
    runInNewContext(app, {document: {getElementById: element}, TextDecoder,
      fetch: async () => ({ok: true, json: async () => data})});
    await element('boot').onclick();
    assert.match(element('status').textContent, /Boot failed: Invalid or unsupported artifact identity/);
  }
});

test('changed SDK is rejected before creating a webroot', async t => {
  const input = await fixture(t);
  await fs.writeFile(path.join(input.sdkPackage, 'dist/web.mjs'), 'changed');
  await assert.rejects(preparePreview(input), /SDK asset hash mismatch/);
  await assert.rejects(fs.access(input.destination));
});

test('a userspace profile cannot be staged as an unbound generic image', async t => {
  const input = await fixture(t);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, profile: 'kas/unkernel-tests/imx93-jaguar-eink.yml'}}),
    /original build receipt and independent expected commit/);
  await fs.access(input.sourceCheckout);
  await assert.rejects(fs.access(input.destination));
});

test('wrong image hash is rejected before creating a webroot', async t => {
  const input = await fixture(t);
  await assert.rejects(preparePreview({...input, expectedHash: '0'.repeat(64),
    buildReceipt: {...input.buildReceipt, imageSha256: '0'.repeat(64)}}), /Image SHA256 mismatch/);
  await assert.rejects(fs.access(input.destination));
});

test('SDK file symlinks are refused even with matching content', async t => {
  const input = await fixture(t);
  const file = path.join(input.sdkPackage, 'dist/web.mjs');
  await fs.rename(file, file + '.original');
  await fs.symlink(file + '.original', file);
  await assert.rejects(preparePreview(input), /must not traverse symlinks/);
});

test('existing output and its evidence remain untouched', async t => {
  const input = await fixture(t);
  await fs.mkdir(input.destination);
  await fs.writeFile(path.join(input.destination, 'old'), 'preserve');
  await assert.rejects(preparePreview(input), /EEXIST/);
  assert.equal(await fs.readFile(path.join(input.destination, 'old'), 'utf8'), 'preserve');
});

test('traversal and incomplete source identity are refused', async t => {
  const input = await fixture(t);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, sourceCommit: 'short'}}), /full source commit/);
  await assert.rejects(preparePreview({...input, sdk: {...input.sdk,
    files: {'../escape': '0'.repeat(64)}}}), /Invalid SDK asset path/);
});

test('native and browser SDK pins agree', async () => {
  const app = await fs.readFile(new URL('./preview/app.mjs', import.meta.url), 'utf8');
  assert.equal(app.match(/data\.sdkVersion !== '([^']+)'/)?.[1], SDK.version);
  assert.equal(app.match(/data\.sdkArchiveSha256 !== '([^']+)'/)?.[1], SDK.archiveSha256);
  assert.equal(SDK.files['dist/node.mjs'], SDK_NODE_SHA256);
  assert.equal(Object.keys(SDK.files).length, 21);
  for (const value of Object.values(SDK.files)) assert.match(value, /^[a-f0-9]{64}$/);
});

test('staging rejects placeholder commits and receipts for other images', async t => {
  const input = await fixture(t);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, sourceCommit: '0'.repeat(40)}}), /full source commit/);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, clean: false}}), /source-bound build receipt/);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, imageSha256: '0'.repeat(64)}}), /source-bound build receipt/);
  await preparePreview(input);
  const file = path.join(input.destination, 'artifact.json');
  const manifest = JSON.parse(await fs.readFile(file));
  manifest.sourceCommit = '0'.repeat(40);
  await fs.writeFile(file, JSON.stringify(manifest));
  await assert.rejects(createPreviewServer(input.destination, {sdk: input.sdk, token}), /invalid artifact manifest/);
  const app = await fs.readFile(new URL('./preview/app.mjs', import.meta.url), 'utf8');
  assert.ok(app.includes('/^0{40}$/.test(data.sourceCommit)'));
});

test('preview directories and copied assets stay private with umask zero', async t => {
  const input = await fixture(t);
  const oldMask = process.umask(0);
  try { await preparePreview(input); }
  finally { process.umask(oldMask); }
  async function check(directory) {
    assert.equal((await fs.stat(directory)).mode & 0o777, 0o700, directory);
    for (const entry of await fs.readdir(directory, {withFileTypes: true})) {
      const target = path.join(directory, entry.name);
      if (entry.isDirectory()) await check(target);
      else assert.equal((await fs.stat(target)).mode & 0o777, 0o600, target);
    }
  }
  await check(input.destination);
});

test('loopback server serves only verified artifacts with Range and isolation headers', async t => {
  const input = await fixture(t);
  await preparePreview(input);
  await fs.writeFile(path.join(input.destination, 'not-an-artifact'), 'private fixture');
  await assert.rejects(createPreviewServer(input.destination, {sdk: input.sdk}), /token is required/);
  const server = await createPreviewServer(input.destination, {sdk: input.sdk, token});
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    for (const resource of ['/', '/artifact.json', '/dd-unkernel-lmp-image.ext4', '/sdk/LICENSE']) {
      assert.equal((await fetch(base + resource)).status, 401);
      assert.equal((await fetch(base + resource, {method: 'HEAD'})).status, 401);
      assert.equal((await fetch(base + resource, {headers: {Authorization: 'Bearer ' + 'd'.repeat(64)}})).status, 401);
    }
    const login = await fetch(base + '/?token=' + token, {redirect: 'manual'});
    assert.equal(login.status, 303);
    assert.equal(login.headers.get('location'), '/');
    assert.match(login.headers.get('set-cookie'), /HttpOnly; SameSite=Strict/);
    const cookie = login.headers.get('set-cookie').split(';')[0];
    assert.equal((await fetch(base + '/artifact.json', {headers: {Cookie: cookie}})).status, 200);
    const request = (url, options = {}) => fetch(url, {...options,
      headers: {Authorization: `Bearer ${token}`, ...options.headers}});
    const root = await request(base + '/');
    assert.equal(root.status, 200);
    assert.equal(root.headers.get('cross-origin-opener-policy'), 'same-origin');
    assert.equal(root.headers.get('cross-origin-embedder-policy'), 'require-corp');
    assert.match(await root.text(), /LmP \+ systemd/);
    const image = base + '/dd-unkernel-lmp-image.ext4';
    const head = await request(image, {method: 'HEAD'});
    assert.equal(head.status, 200);
    assert.equal(head.headers.get('content-length'), String('fixture image'.length));
    assert.equal(await head.text(), '');
    const range = await request(image, {headers: {Range: 'bytes=0-3'}});
    assert.equal(range.status, 206);
    assert.equal(range.headers.get('content-range'), 'bytes 0-3/13');
    assert.equal(await range.text(), 'fixt');
    const suffix = await request(image, {headers: {Range: 'bytes=-5'}});
    assert.equal(suffix.status, 206);
    assert.equal(await suffix.text(), 'image');
    for (const value of ['bytes=-0', 'bytes=999-', 'bytes=3-1', 'bytes=0-1,3-4']) {
      const response = await request(image, {headers: {Range: value}});
      assert.equal(response.status, 416, value);
      await response.text();
    }
    for (const resource of ['/not-an-artifact', '/sdk/../not-an-artifact', '/%00', '/.git/config']) {
      const response = await request(base + resource);
      assert.equal(response.status, 404, resource);
      assert.doesNotMatch(await response.text(), /private fixture/);
    }
    const write = await fetch(base + '/', {method: 'POST', body: 'not accepted'});
    assert.equal(write.status, 405);
    await write.text();
    // fetch may normalize Host to the URL; exercise the wire header explicitly.
    const hostStatus = await new Promise((resolve, reject) => {
      const request = get(base + '/', {headers: {Host: 'external.example'}}, response => {
        response.resume();
        response.on('end', () => resolve(response.statusCode));
      });
      request.on('error', reject);
    });
    assert.equal(hostStatus, 403);
  } finally {
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
});

test('server refuses changed artifacts and cannot expand the allowlist', async t => {
  const input = await fixture(t);
  await preparePreview(input);
  await fs.writeFile(path.join(input.destination, 'dd-unkernel-lmp-image.ext4'), 'changed');
  await assert.rejects(createPreviewServer(input.destination, {sdk: input.sdk, token}), /Artifact hash mismatch/);
  const manifestPath = path.join(input.destination, 'artifact.json');
  const manifest = JSON.parse(await fs.readFile(manifestPath));
  manifest.artifacts['secret'] = '0'.repeat(64);
  await fs.writeFile(manifestPath, JSON.stringify(manifest));
  await assert.rejects(createPreviewServer(input.destination, {sdk: input.sdk, token}), /Artifact allowlist mismatch/);
});

test('staging rejects non-existent, wrong-tree, stale and dirty receipt sources', async t => {
  const input = await fixture(t);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, sourceCommit: 'a'.repeat(40)}}), /differs from expected/);
  await assert.rejects(preparePreview({...input,
    buildReceipt: {...input.buildReceipt, sourceTree: 'b'.repeat(40)}}), /source tree does not match/);
  await fs.writeFile(path.join(input.sourceCheckout, 'fixture'), 'dirty');
  await assert.rejects(preparePreview(input), /Dirty source/);
  await assert.rejects(fs.access(input.destination));
});
