// SPDX-License-Identifier: MIT
// Host-only receipt fixtures; no real Git, SDK or guest execution. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {bindBuild} from './accept-userspace.mjs';
import {preparePreview, SDK} from './prepare-preview.mjs';
import {createPreviewServer} from './serve-preview.mjs';

test('unbound, dirty, wrong-source and wrong-image receipts fail before source/SDK execution', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-profile-binding-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  const receiptFile = path.join(dir, 'build.json');
  const base = {schema: 1, clean: true, sourceCommit: 'a'.repeat(40), sourceTree: 'b'.repeat(40),
    imageSha256: 'c'.repeat(64), profile: 'kas/unkernel-tests/imx93-jaguar-eink.yml',
    resolved: {machine: 'imx93-jaguar-eink'}};
  for (const change of [{schema: 2}, {clean: false}, {sourceCommit: 'd'.repeat(40)},
    {imageSha256: 'e'.repeat(64)}, {sourceTree: '0'.repeat(40)},
    {profile: '../../outside'}, {resolved: {machine: 'unknown'}}]) {
    await fs.writeFile(receiptFile, JSON.stringify({...base, ...change}));
    await assert.rejects(bindBuild({receiptFile, expectedCommit: base.sourceCommit,
      expectedHash: base.imageSha256, sourceCheckout: '/not-a-source', image: '/not-an-image'}));
  }
  await assert.rejects(bindBuild({expectedCommit: 'main'}), /independent exact/);
});

test('complete binding passes and rejects changes in every saved input', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-complete-binding-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  const sourceCheckout = path.join(dir, 'source');
  const scripts = fileURLToPath(new URL('.', import.meta.url));
  const run = promisify(execFile);
  const hash = data => createHash('sha256').update(data).digest('hex');
  const identity = {sourceCommit: 'a'.repeat(40), sourceTree: 'b'.repeat(40), clean: true};
  const machine = 'imx93-jaguar-eink';
  const profile = `kas/unkernel-tests/${machine}.yml`;
  await fs.mkdir(path.join(sourceCheckout, 'kas/unkernel-tests'), {recursive: true});
  await fs.mkdir(path.join(sourceCheckout, 'layers/fixture'), {recursive: true});
  await fs.mkdir(path.join(sourceCheckout, 'scripts/unkernel'), {recursive: true});
  await fs.writeFile(path.join(sourceCheckout, profile), 'fixture profile\n');
  await fs.writeFile(path.join(sourceCheckout, 'kas/arm64-unkernel-base.yml'),
    `repos:\n  source:\n    path: .\n  fixture:\n    path: layers/fixture\n    commit: ${identity.sourceCommit}\n`);
  const mockGit = path.join(dir, 'mock-git');
  await fs.writeFile(mockGit, '#!/bin/sh\ncase "$3:$4" in\n' +
    `  rev-parse:--show-toplevel) printf '%s\\n' "$2" ;;\n` +
    `  rev-parse:HEAD) echo ${identity.sourceCommit} ;;\n` +
    `  'rev-parse:HEAD^{tree}') echo ${identity.sourceTree} ;;\n` +
    `  status:*) printf '%s' "\${MOCK_GIT_DIRTY:-}" ;;\n  *) exit 2 ;;\nesac\n`, {mode: 0o700});
  const previous = process.env.BRIAR_GIT;
  process.env.BRIAR_GIT = mockGit;
  t.after(() => { if (previous === undefined) delete process.env.BRIAR_GIT; else process.env.BRIAR_GIT = previous; });
  const descriptor = path.join(sourceCheckout, 'scripts/unkernel/public-test-inputs.json');
  await fs.copyFile(path.join(scripts, 'public-test-inputs.json'), descriptor);
  const environment = path.join(dir, 'image.env');
  const values = {MACHINE: machine, DISTRO: 'lmp-base', TARGET_ARCH: 'aarch64',
    PN: 'dd-unkernel-userspace-image', DD_UNKERNEL_USERSPACE_TEST: '1', LMP_USER: 'fio',
    'VIRTUAL-RUNTIME_init_manager': 'systemd', 'PREFERRED_PROVIDER_virtual/kernel': 'linux-imx',
    IMAGE_FSTYPES: 'ext4', DISTRO_FEATURES: 'pam systemd',
    IMAGE_INSTALL: 'systemd dd-unkernel-runtime', ROOTFS_POSTPROCESS_COMMAND: 'dd_unkernel_test_identity;',
    DD_UNKERNEL_USERSPACE_PACKAGES: ''};
  const mapping = JSON.parse((await run('python3', ['-c',
    'import importlib.util,json,sys; s=importlib.util.spec_from_file_location("signing",sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(json.dumps(m.SIGNING_FILES))',
    path.join(scripts, 'signing-inputs.py')])).stdout);
  for (const [variable, name] of Object.entries(mapping))
    values[variable] = `/proof/unkernel-test-${machine}/conf/factory-keys/${name}`;
  values.UEFI_SIGN_KEYDIR = `/proof/unkernel-test-${machine}/conf/factory-keys/uefi`;
  await fs.writeFile(environment, Object.entries(values).map(([k,v]) => `${k}="${v}"`).join('\n'));
  const python = async (name, args) => JSON.parse((await run('python3', [path.join(scripts, name), ...args])).stdout);
  const kernelEnvironment = path.join(dir, 'kernel.env');
  const kernelValues = {MACHINE: machine, DISTRO: 'lmp-base', TARGET_ARCH: 'aarch64',
    PN: 'linux-lmp-fslc-imx', DD_UNKERNEL_USERSPACE_TEST: '1', TOOLCHAIN: 'clang',
    READELF: 'aarch64-lmp-linux-llvm-readelf', DEPENDS: 'clang-cross-aarch64'};
  await fs.writeFile(kernelEnvironment, Object.entries(kernelValues).map(([k,v]) => `${k}="${v}"`).join('\n'));
  const image = path.join(dir, 'image.ext4');
  const receiptFile = path.join(dir, 'build.json');
  const imageName = `dd-unkernel-userspace-image-${machine}-20261211031901.ext4`;
  const manifestName = imageName.replace(/\.ext4$/, '.manifest');
  const manifest = path.join(dir, manifestName);
  await fs.writeFile(image, 'fixture image, not bootable');
  await fs.writeFile(manifest, 'systemd fixture aarch64\n');
  const build = {schema: 1, ...identity, profile, profileSha256: hash(await fs.readFile(path.join(sourceCheckout, profile))),
    imageSha256: hash(await fs.readFile(image)),
    imageArtifacts: {imageName, manifestName},
    resolved: await python('check-userspace-config.py', [environment, machine]),
    kernelToolchain: await python('check-userspace-config.py', ['--kernel', kernelEnvironment, machine]),
    dependencies: {source: identity, fixture: identity},
    testSigningInputs: await python('signing-inputs.py', [descriptor, '--environment', environment]),
    packageManifests: {[manifestName]: hash(await fs.readFile(manifest))}};
  await fs.writeFile(receiptFile, JSON.stringify(build));
  const input = {sourceCheckout, receiptFile, expectedCommit: identity.sourceCommit, image, expectedHash: build.imageSha256};
  const accepted = await bindBuild(input);
  assert.equal(accepted.machine, machine);
  assert.deepEqual(accepted.harnessSource, identity);
  assert.equal(accepted.testSigningInputs.deploymentTrust, false);
  assert.deepEqual(accepted.kernelToolchain, build.kernelToolchain);
  assert.deepEqual(accepted.imageArtifacts, build.imageArtifacts);
  assert.equal(accepted.buildReceiptSha256, hash(await fs.readFile(receiptFile)));
  assert.equal(accepted.buildReceiptHashMode, 'raw-file-bytes');
  const originalBytes = await fs.readFile(receiptFile);
  await fs.writeFile(receiptFile, JSON.stringify(Object.fromEntries(Object.entries(build).reverse()), null, 2) + '\n');
  const reformatted = await bindBuild(input);
  assert.notEqual(reformatted.buildReceiptSha256, accepted.buildReceiptSha256);
  assert.equal(reformatted.buildReceiptSha256, hash(await fs.readFile(receiptFile)));
  assert.equal(reformatted.sourceCommit, accepted.sourceCommit);
  await fs.writeFile(receiptFile, originalBytes);
  const sdkPackage = path.join(dir, 'package');
  await fs.mkdir(path.join(sdkPackage, 'dist'), {recursive: true});
  const sdkFiles = {'dist/web.mjs': 'throw new Error("fixture SDK must not run")', LICENSE: 'fixture licence'};
  for (const [file, contents] of Object.entries(sdkFiles))
    await fs.writeFile(path.join(sdkPackage, file), contents);
  const sdk = {version: SDK.version, archiveSha256: SDK.archiveSha256,
    files: Object.fromEntries(Object.entries(sdkFiles).map(([name, text]) => [name, hash(text)]))};
  const previewInput = {...input, buildReceipt: build, sdkPackage, sdk, destination: path.join(dir, 'preview')};
  await assert.rejects(preparePreview({...previewInput, expectedCommit: undefined}), /independent expected commit/);
  await assert.rejects(preparePreview({...previewInput, receiptFile: undefined}), /original build receipt/);
  const staged = await preparePreview(previewInput);
  assert.deepEqual(staged.profileBinding, accepted);
  assert.equal(staged.buildReceiptHashMode, 'raw-file-bytes');
  assert.equal(staged.buildReceiptSha256, accepted.buildReceiptSha256);
  assert.equal(staged.artifacts['profile-proof.mjs'], hash(await fs.readFile(path.join(scripts, 'profile-proof.mjs'))));
  const artifactFile = path.join(previewInput.destination, 'artifact.json');
  const token = 'c'.repeat(64); // Synthetic fixture, not a launch token.
  await createPreviewServer(previewInput.destination, {sdk, token});
  await fs.writeFile(artifactFile, JSON.stringify({...staged,
    profileBinding: {...staged.profileBinding, factoryOtaAcceptance: true}}));
  await assert.rejects(createPreviewServer(previewInput.destination, {sdk, token}), /invalid userspace profile/);
  await fs.writeFile(artifactFile, JSON.stringify(staged));
  await fs.writeFile(artifactFile, JSON.stringify({...staged, sourceTree: undefined,
    profileBinding: {...staged.profileBinding, sourceTree: undefined}}));
  await assert.rejects(createPreviewServer(previewInput.destination, {sdk, token}), /invalid artifact manifest/);
  await fs.writeFile(artifactFile, JSON.stringify(staged));
  for (const [file, message] of [[image, /Image\/profile/],
    [path.join(sourceCheckout, profile), /Image\/profile/], [environment, /metadata binding/],
    [kernelEnvironment, /Kernel toolchain binding/],
    [manifest, /manifest binding/], [descriptor, /signing input binding/]]) {
    const saved = await fs.readFile(file);
    await fs.appendFile(file, '\n');
    await assert.rejects(bindBuild(input), message);
    await fs.writeFile(file, saved);
  }
  await fs.rename(kernelEnvironment, kernelEnvironment + '.saved');
  await assert.rejects(bindBuild(input));
  await fs.rename(kernelEnvironment + '.saved', kernelEnvironment);
  for (const changes of [{dependencies: {}}, {testSigningInputs: null}, {packageManifests: {}},
    {kernelToolchain: undefined}, {kernelToolchain: {...build.kernelToolchain, toolchain: 'gcc'}},
    {imageArtifacts: undefined},
    {imageArtifacts: {...build.imageArtifacts, manifestName: 'stale.manifest'}},
    {packageManifests: {...build.packageManifests, 'stale.manifest': 'a'.repeat(64)}},
    {sourceTree: 'e'.repeat(40)}]) {
    await fs.writeFile(receiptFile, JSON.stringify({...build, ...changes}));
    await assert.rejects(bindBuild(input));
  }
  await fs.writeFile(receiptFile, JSON.stringify(build));
  process.env.MOCK_GIT_DIRTY = ' M dirty';
  try { await assert.rejects(bindBuild(input), /Dirty source/); }
  finally { delete process.env.MOCK_GIT_DIRTY; }
});
