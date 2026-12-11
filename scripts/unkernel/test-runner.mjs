// SPDX-License-Identifier: MIT
// Host-only runner unit tests: no SDK import, guest or Yocto execution.
// Assisted-by: Briar.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {execFile, spawnSync} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {acceptance, imageSha256} from './test-guest.mjs';
import {verifySdkEntry} from './sdk.mjs';

test('only the verified package entry can resolve SDK sibling chunks', async t => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-sdk-entry-'));
  t.after(() => fs.rm(root, {recursive: true, force: true}));
  await fs.mkdir(path.join(root, 'dist/_chunks'), {recursive: true});
  await fs.mkdir(path.join(root, 'other/_chunks'), {recursive: true});
  const entry = path.join(root, 'dist/node.mjs');
  const chunk = path.join(root, 'dist/_chunks/probe.mjs');
  await fs.writeFile(entry, 'import "./_chunks/probe.mjs";');
  await fs.writeFile(chunk, 'throw new Error("SDK_IMPORTED_DURING_VERIFICATION");');
  const sdk = {files: {'dist/node.mjs': await imageSha256(entry),
    'dist/_chunks/probe.mjs': await imageSha256(chunk)}};
  assert.deepEqual(await verifySdkEntry(entry, sdk), {entry, sdkAssetCount: 2});
  const copied = path.join(root, 'other/node.mjs');
  await fs.copyFile(entry, copied);
  await fs.writeFile(path.join(root, 'other/_chunks/probe.mjs'), 'throw new Error("UNVERIFIED_SIBLING_CHUNK");');
  assert.equal(await imageSha256(copied), sdk.files['dist/node.mjs']);
  await assert.rejects(verifySdkEntry(copied, sdk), /verified package dist\/node.mjs/);
});

test('minimal guest shadow check accepts only one locked fio entry without leaking fields', async () => {
  const proof = await fs.readFile(new URL('./guest-proof.sh', import.meta.url), 'utf8');
  const program = proof.match(/if awk -F: '([^']+)' \/etc\/shadow; then/)[1];
  for (const [input, pass] of [
    ['fio:!:1000:\n', true], ['fio:*:1000:\n', true],
    ['fio:!synthetic:1000:\n', true], ['fio::1000:\n', false],
    ['fio:synthetic:1000:\n', false], ['root:!:0:\n', false],
    ['fio:!:1000:\nfio:!:1000:\n', false],
  ]) {
    const result = spawnSync('awk', ['-F:', program], {input, encoding: 'utf8'});
    assert.equal(result.status, pass ? 0 : 1);
    assert.equal(result.stdout, '');
    assert.equal(result.stderr, '');
  }
});

async function fixture(t) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'unkernel-runner-'));
  t.after(() => fs.rm(dir, {recursive: true, force: true}));
  const image = path.join(dir, 'fixture.ext4');
  await fs.writeFile(image, 'mock image, never booted');
  return {image, expectedHash: await imageSha256(image), resultDir: path.join(dir, 'results')};
}

function mockKernel({failAt = -1, mutate, omitMarkers = false, failStop = false, freshFault,
  profileIdentity = null, pipelineFailure = false} = {}) {
  const state = {starts: 0, stops: 0, calls: []};
  return {state, createKernel: async options => {
    state.starts++;
    assert.equal(options.net, false);
    assert.deepEqual(options.mounts, []);
    assert.equal(options.cpus, 1);
    assert.equal(options.memoryMiB, 1024);
    return {
      exec: async (file, args, settings) => {
        state.calls.push({file, args, settings});
        if (file === '/bin/cat' && profileIdentity)
          return {exitCode: 0, stdout: JSON.stringify(profileIdentity), stderr: ''};
        if (args.some(arg => arg.includes('gst-launch-1.0')))
          return {exitCode: pipelineFailure ? 1 : 0, stdout: '', stderr: ''};
        if (mutate) await mutate();
        if (state.calls.length === 4 && freshFault) {
          const fragment = settings.input.slice(settings.input.indexOf('failed_units='),
            settings.input.indexOf('test -c /dev/hvc0'));
          const stub = freshFault === 'query'
            ? 'systemctl() { return 1; }\n'
            : 'systemctl() { if [ "$1" = --failed ]; then return 0; fi; return 3; }\n';
          const result = spawnSync('sh', ['-ec', stub + fragment + '\necho FRESH_LMP_BOOT_PASS'], {encoding: 'utf8'});
          return {exitCode: result.status, stdout: result.stdout, stderr: result.stderr};
        }
        return {exitCode: state.calls.length === failAt ? 1 : 0,
          stdout: omitMarkers ? '' : 'LMP_SYSTEMD_PROOF_PASS\nFRESH_LMP_BOOT_PASS\n', stderr: ''};
      },
      stop: async () => {
        state.stops++;
        if (failStop) throw new Error('Mock shutdown failed');
      },
    };
  }};
}

test('board profile identity and CPU pipeline are checked again after reset', async t => {
  const input = await fixture(t);
  const identity = {schema: 1, mode: 'userspace-test-only', machine: 'imx8mm-jaguar-dt510',
    targetArch: 'aarch64', distro: 'lmp-base', additionalPackages: ['gstreamer1.0'],
    hardwareAcceptance: false, factoryOtaAcceptance: false};
  const profileBinding = {machine: identity.machine, imageSha256: input.expectedHash,
    additionalPackages: identity.additionalPackages};
  const mock = mockKernel({profileIdentity: identity});
  await acceptance({...input, createKernel: mock.createKernel, profileBinding});
  assert.equal(mock.state.calls.filter(call => call.file === '/bin/cat').length, 2);
  assert.equal(mock.state.calls.filter(call => call.args.some(arg => arg.includes('gst-launch-1.0'))).length, 2);
  const receipt = JSON.parse(await fs.readFile(path.join(input.resultDir, 'acceptance.json'), 'utf8'));
  assert.equal(receipt.profileBinding.machine, identity.machine);
});

test('wrong board marker or failed CPU pipeline cannot leave a pass receipt', async t => {
  for (const failure of ['identity', 'pipeline']) {
    const input = await fixture(t);
    const identity = {schema: 1, mode: 'userspace-test-only', machine: 'imx8mm-jaguar-dt510',
      targetArch: 'aarch64', distro: 'lmp-base', additionalPackages: [],
      hardwareAcceptance: false, factoryOtaAcceptance: false};
    const binding = {machine: identity.machine, imageSha256: input.expectedHash, additionalPackages: []};
    if (failure === 'identity') identity.machine = 'imx93-jaguar-eink';
    const mock = mockKernel({profileIdentity: identity, pipelineFailure: failure === 'pipeline'});
    await assert.rejects(acceptance({...input, createKernel: mock.createKernel, profileBinding: binding}));
    await assert.rejects(fs.stat(path.join(input.resultDir, 'acceptance.json')), {code: 'ENOENT'});
    assert.equal(mock.state.stops, 1);
  }
});

test('failed final source validation prevents an otherwise successful native pass', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  await assert.rejects(acceptance({...input, createKernel: mock.createKernel,
    finalValidation: async () => { throw new Error('source changed'); }}), /source changed/);
  assert.equal(mock.state.stops, 2);
  await assert.rejects(fs.stat(path.join(input.resultDir, 'acceptance.json')), {code: 'ENOENT'});
});

test('selected SDK identity is recorded without claiming injected mocks verified an SDK', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  await acceptance({...input, createKernel: mock.createKernel, sdkVersion: '1.2.3-test',
    sdkArchiveSha256: 'a'.repeat(64), sdkManifestSha256: 'b'.repeat(64)});
  const receipt = JSON.parse(await fs.readFile(path.join(input.resultDir, 'acceptance.json'), 'utf8'));
  assert.equal(receipt.requiredSdk, '1.2.3-test');
  assert.equal(receipt.sdkArchiveSha256, 'a'.repeat(64));
  assert.equal(receipt.sdkManifestSha256, 'b'.repeat(64));
  assert.match(receipt.sdkVerification, /no SDK verification/);
});

test('success binds image, fio identity, isolation and fresh kernel', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  await acceptance({...input, createKernel: mock.createKernel});
  assert.equal(mock.state.starts, 2);
  assert.equal(mock.state.stops, 2);
  assert.equal(mock.state.calls[1].settings.user, 'fio');
  assert.match(mock.state.calls[1].args[1], /id -g/);
  assert.equal(mock.state.calls[2].settings.user, 'fio');
  assert.equal(mock.state.calls[4].settings.user, 'fio');
  assert.match(mock.state.calls[4].args[1], /id -g/);
  const fresh = mock.state.calls[3];
  assert.deepEqual(fresh.args, ['-s']);
  assert.match(fresh.settings.input, /test ! -e/);
  const proof = await fs.readFile(new URL('./guest-proof.sh', import.meta.url), 'utf8');
  assert.ok(fresh.settings.input.includes(proof));
  const receipt = JSON.parse(await fs.readFile(path.join(input.resultDir, 'acceptance.json')));
  assert.equal(receipt.sha256, input.expectedHash);
});

for (const freshFault of ['query', 'inactive-service']) {
  test(`fresh boot rejects ${freshFault} without writing a pass`, async t => {
    const input = await fixture(t);
    const mock = mockKernel({freshFault});
    await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /Guest check failed: fresh-boot/);
    assert.equal(mock.state.stops, 2);
    await assert.rejects(fs.access(path.join(input.resultDir, 'acceptance.json')));
  });
}

test('acceptance evidence stays private with umask zero', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  const oldMask = process.umask(0);
  try { await acceptance({...input, createKernel: mock.createKernel}); }
  finally { process.umask(oldMask); }
  assert.equal((await fs.stat(input.resultDir)).mode & 0o777, 0o700);
  for (const file of await fs.readdir(input.resultDir))
    assert.equal((await fs.stat(path.join(input.resultDir, file))).mode & 0o777, 0o600, file);
});

test('wrong image hash prevents kernel creation', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  await assert.rejects(acceptance({...input, expectedHash: '0'.repeat(64), createKernel: mock.createKernel}), /mismatch/);
  assert.equal(mock.state.starts, 0);
});

test('fresh boot and final image check wait for actual VM exit', async t => {
  const input = await fixture(t);
  const mock = mockKernel();
  let active = 0, exited = 0;
  const createKernel = async options => {
    assert.equal(active, 0, 'previous guest must exit before replacement');
    active++;
    const vm = await mock.createKernel(options);
    let resolveExit;
    const completion = new Promise(resolve => { resolveExit = resolve; });
    const stop = vm.stop;
    vm.exited = completion;
    vm.stop = async () => {
      await stop();
      setImmediate(async () => {
        active--; exited++;
        if (exited === 2) await fs.writeFile(input.image, 'changed at actual final exit');
        resolveExit();
      });
    };
    return vm;
  };
  await assert.rejects(acceptance({...input, createKernel}), /Base image changed/);
  assert.equal(active, 0);
  assert.equal(exited, 2);
  await assert.rejects(fs.access(path.join(input.resultDir, 'acceptance.json')));
});

for (const failAt of [1, 2, 3, 4, 5]) {
  test(`failed guest phase ${failAt} stops the kernel and never writes a pass`, async t => {
    const input = await fixture(t);
    const mock = mockKernel({failAt});
    await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /Guest check failed/);
    assert.equal(mock.state.stops, mock.state.starts);
    await assert.rejects(fs.access(path.join(input.resultDir, 'acceptance.json')));
  });
}

test('changed base image cannot pass acceptance', async t => {
  const input = await fixture(t);
  const mock = mockKernel({mutate: () => fs.writeFile(input.image, 'changed')});
  await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /Base image changed/);
  assert.equal(mock.state.stops, 2);
});

test('existing result directory is not overwritten', async t => {
  const input = await fixture(t);
  await fs.mkdir(input.resultDir);
  const mock = mockKernel();
  await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /EEXIST/);
  assert.equal(mock.state.starts, 0);
});

test('zero exit without proof marker is not a pass', async t => {
  const input = await fixture(t);
  const mock = mockKernel({omitMarkers: true});
  await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /Guest check failed/);
  assert.equal(mock.state.stops, 1);
  await assert.rejects(fs.access(path.join(input.resultDir, 'acceptance.json')));
});

test('shutdown failure cannot leave a pass receipt', async t => {
  const input = await fixture(t);
  const mock = mockKernel({failStop: true});
  await assert.rejects(acceptance({...input, createKernel: mock.createKernel}), /shutdown failed/);
  await assert.rejects(fs.access(path.join(input.resultDir, 'acceptance.json')));
});

test('CLI rejects a changed SDK before importing its code', async t => {
  const input = await fixture(t);
  const entry = path.join(path.dirname(input.image), 'node.mjs');
  await fs.writeFile(entry, 'throw new Error("SDK_IMPORTED_WITHOUT_VERIFICATION");');
  await assert.rejects(promisify(execFile)(process.execPath, [
    fileURLToPath(new URL('./test-guest.mjs', import.meta.url)),
    entry, input.image, input.expectedHash, input.resultDir,
  ]), error => {
    assert.equal(error.code, 1);
    assert.match(error.stderr, /SDK Node entry SHA256 mismatch/);
    assert.doesNotMatch(error.stderr, /SDK_IMPORTED_WITHOUT_VERIFICATION/);
    return true;
  });
  await assert.rejects(fs.access(input.resultDir));
});
