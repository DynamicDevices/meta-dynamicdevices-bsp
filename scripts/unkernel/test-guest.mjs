// SPDX-License-Identifier: MIT
// Finite ai-tools native acceptance. Assisted-by: Briar.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {imageSha256} from './hash.mjs';
import {SDK, loadSdkManifest, verifySdkEntry} from './sdk.mjs';
export {imageSha256};

// Node entry from the unchanged archive verified during the original proof.
export const SDK_NODE_SHA256 = 'bcea031a6a4d59de33282f7ffa849d9727438c6fd99e9c2a163d7242f3c5ba83';

// Injection is for host-side unit tests; the CLI always imports the selected SDK.
export async function acceptance({createKernel, image, expectedHash, resultDir, sdkNodeSha256 = null,
  sdkAssetCount = 0, sdkVersion = SDK.version, sdkArchiveSha256 = SDK.archiveSha256,
  sdkManifestSha256 = null, profileBinding = null, finalValidation = async () => {}}) {
  if (!/^[a-f0-9]{64}$/.test(expectedHash || ''))
    throw new Error('Expected image SHA256 must be 64 lowercase hex characters');
  const before = await imageSha256(image);
  if (before !== expectedHash) throw new Error('Image SHA256 mismatch before boot');
  if (profileBinding && (!['imx8mm-jaguar-dt510', 'imx93-jaguar-eink'].includes(profileBinding.machine) ||
      profileBinding.imageSha256 !== expectedHash))
    throw new Error('Profile binding does not match the selected image/MACHINE');
  // Refuse to overwrite evidence from an earlier execution.
  await fs.mkdir(resultDir, {mode: 0o700});
  const boot = [];
  const decoder = new TextDecoder();
  let vm;
  const start = () => createKernel({
    distro: path.resolve(image), memoryMiB: 1024, cpus: 1,
    net: false, mounts: [],
    onOutput: bytes => boot.push(decoder.decode(bytes, {stream: true})),
    log: line => boot.push(String(line) + '\n'),
  });
  const record = async (name, result, marker) => {
    await fs.writeFile(path.join(resultDir, name), result.stdout + result.stderr, {mode: 0o600, flag: 'wx'});
    if (result.exitCode !== 0 || (marker && !result.stdout.includes(marker)))
      throw new Error(`Guest check failed: ${name}`);
  };
  const profileProof = async prefix => {
    if (!profileBinding) return;
    const result = await vm.exec('/bin/cat', ['/usr/lib/dd-unkernel-test.json'], {
      user: 'root', timeout: 10000, maxBuffer: 8192,
    });
    await record(prefix + 'profile-identity.txt', result);
    const identity = JSON.parse(result.stdout);
    if (identity.schema !== 1 || identity.mode !== 'userspace-test-only' ||
        identity.machine !== profileBinding.machine || identity.targetArch !== 'aarch64' ||
        identity.distro !== 'lmp-base' || identity.hardwareAcceptance !== false ||
        identity.factoryOtaAcceptance !== false ||
        JSON.stringify(identity.additionalPackages) !== JSON.stringify(profileBinding.additionalPackages))
      throw new Error('Guest profile identity differs from bound build receipt');
    if (profileBinding.machine === 'imx8mm-jaguar-dt510') {
      await record(prefix + 'cpu-gstreamer.txt', await vm.exec('/bin/sh', ['-ec',
        'gst-launch-1.0 -q videotestsrc num-buffers=3 ! videoconvert ! fakesink'], {
        user: 'fio', timeout: 30000, maxBuffer: 8192,
      }));
    }
  };
  try {
    vm = await start();
    const input = await fs.readFile(new URL('./guest-proof.sh', import.meta.url), 'utf8');
    await record('guest-proof.txt', await vm.exec('/bin/sh', ['-s'], {
      user: 'root', input, timeout: 150000, maxBuffer: 65536,
    }), 'LMP_SYSTEMD_PROOF_PASS');
    await profileProof('');
    await record('fio-exec.txt', await vm.exec('/bin/sh', ['-ec',
      'test "$(id -u)" = 1000; test "$(id -g)" = 1000; id'], {
      user: 'fio', timeout: 15000, maxBuffer: 4096,
    }));
    await record('reset-marker.txt', await vm.exec('/bin/sh', ['-ec',
      'echo old > /tmp/briar-lmp-reset-marker'], {
      user: 'fio', timeout: 10000, maxBuffer: 4096,
    }));
    await vm.stop();
    if (vm.exited) await vm.exited;
    vm = undefined;
    vm = await start();
    // Recheck the complete services/console/account/sandbox contract after reset.
    await record('fresh-boot.txt', await vm.exec('/bin/sh', ['-s'], {
      user: 'root', timeout: 60000, maxBuffer: 65536,
      input: 'set -eu\ntest ! -e /tmp/briar-lmp-reset-marker\n' + input + '\nprintf "FRESH_LMP_BOOT_PASS\\n"\n',
    }), 'FRESH_LMP_BOOT_PASS');
    await profileProof('fresh-');
    await record('fresh-fio-exec.txt', await vm.exec('/bin/sh', ['-ec',
      'test "$(id -u)" = 1000; test "$(id -g)" = 1000; test ! -e /tmp/briar-lmp-reset-marker; id'], {
      user: 'fio', timeout: 15000, maxBuffer: 4096,
    }));
  } finally {
    // Stop the guest even if writing diagnostics fails.
    try {
      await vm?.stop();
      if (vm?.exited) await vm.exited;
    }
    finally {
      boot.push(decoder.decode());
      await fs.writeFile(path.join(resultDir, 'guest-boot.log'), boot.join(''), {mode: 0o600, flag: 'wx'});
    }
  }
  const after = await imageSha256(image);
  if (after !== before) throw new Error('Base image changed during acceptance');
  await finalValidation();
  await fs.writeFile(path.join(resultDir, 'acceptance.json'), JSON.stringify({
    result: 'pass', image: path.basename(image), sha256: after,
    requiredSdk: sdkVersion,
    sdkArchiveSha256,
    sdkManifestSha256,
    profileBinding,
    verifiedSdkNodeEntrySha256: sdkNodeSha256,
    verifiedSdkAssetCount: sdkAssetCount,
    sdkVerification: sdkAssetCount ? 'pinned SDK files and licences checked by CLI before import' : 'injected test interface; no SDK verification',
    network: false, mounts: [],
    reset: 'new kernel instance, not browser Reset acceptance',
  }, null, 2) + '\n', {mode: 0o600, flag: 'wx'});
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const [entry, image, expectedHash, resultDir, ...extra] = process.argv.slice(2);
  if (!entry || !image || !expectedHash || !resultDir ||
      (extra.length && (extra.length !== 3 || extra[0] !== '--sdk-manifest')))
    throw new Error('Usage: node test-guest.mjs VERIFIED_SDK_NODE_ENTRY IMAGE EXPECTED_SHA256 NEW_RESULT_DIR [--sdk-manifest FILE EXPECTED_SHA256]');
  // Also retain the outer service's independent five-minute deadline.
  const deadline = setTimeout(() => {
    console.error('Native acceptance exceeded 240 seconds');
    process.exit(124);
  }, 240000);
  try {
    // Alternative manifests are explicit data pins, not execution authority.
    // The executing project grant must separately admit the selected SDK.
    const selected = extra.length
      ? await loadSdkManifest(extra[1], extra[2])
      : await loadSdkManifest(new URL('./sdk-files.json', import.meta.url).pathname,
          await imageSha256(new URL('./sdk-files.json', import.meta.url)));
    const sdk = selected.sdk;
    const sdkNodeSha256 = await imageSha256(entry);
    if (sdkNodeSha256 !== (extra.length ? sdk.files['dist/node.mjs'] : SDK_NODE_SHA256))
      throw new Error('SDK Node entry SHA256 mismatch');
    const verified = await verifySdkEntry(entry, sdk);
    const {sdkAssetCount} = verified;
    const {createKernel} = await import(pathToFileURL(verified.entry));
    await acceptance({createKernel, image, expectedHash, resultDir, sdkNodeSha256, sdkAssetCount,
      sdkVersion: sdk.version, sdkArchiveSha256: sdk.archiveSha256,
      sdkManifestSha256: selected.manifestSha256});
    console.log('LMP_NATIVE_ACCEPTANCE_PASS');
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  } finally { clearTimeout(deadline); }
}
