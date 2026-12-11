// SPDX-License-Identifier: MIT
// No host-specific addresses or approval deadlines. Assisted-by: Briar.
import {checkProfileBinding, runProfileProof} from './profile-proof.mjs';
const $ = id => document.getElementById(id);
const decoder = new TextDecoder();
let vm, output = '', manifest;
function show(text) {
  output = (output + text).slice(-20000);
  $('output').textContent = output;
  $('output').scrollTop = $('output').scrollHeight;
}
function busy(value) {
  for (const id of ['proof', 'run', 'reset']) $(id).disabled = value || !vm;
  $('boot').disabled = value || Boolean(vm);
}
async function identity() {
  if (manifest) return;
  const response = await fetch('./artifact.json', {cache: 'no-store'});
  if (!response.ok) throw new Error('Missing ready artifact manifest');
  const data = await response.json();
  if (data.schema !== 1 || !/^[a-f0-9]{64}$/.test(data.imageSha256 || '') ||
      !/^[a-f0-9]{40}$/.test(data.sourceTree || '') || /^0{40}$/.test(data.sourceTree) ||
      !/^[a-f0-9]{40}$/.test(data.sourceCommit || '') || /^0{40}$/.test(data.sourceCommit) ||
      data.sdkVersion !== '0.3.0-261202-b033dc7' ||
      data.sdkArchiveSha256 !== '8d080d9446794c444e5a86704781d23e7ce33638c795d2293338a728977a91c3')
    throw new Error('Invalid or unsupported artifact identity');
  if (data.profileBinding) {
    checkProfileBinding(data.profileBinding, data.imageSha256);
    if (data.profileBinding.sourceCommit !== data.sourceCommit || data.profileBinding.sourceTree !== data.sourceTree ||
        data.profileBinding.hardwareAcceptance !== false || data.profileBinding.factoryOtaAcceptance !== false ||
        data.profileBinding.testSigningInputs?.deploymentTrust !== false)
      throw new Error('Invalid userspace-only profile identity');
  }
  manifest = data;
  $('artifact').textContent = `${data.profileBinding ? data.profileBinding.machine + ' — userspace test only; no hardware/OTA acceptance. ' : ''}` +
    `Source ${data.sourceCommit}; image SHA256 ${data.imageSha256}; SDK ${data.sdkVersion}.`;
}
async function boot() {
  if (vm) return;
  busy(true);
  $('status').textContent = 'Booting LmP image…';
  try {
    await identity();
    const {createKernel} = await import('./sdk/web.mjs');
    vm = await createKernel({distro: './dd-unkernel-lmp-image.ext4', memoryMiB: 1024,
      cpus: 1, net: false, mounts: [], onOutput: bytes => show(decoder.decode(bytes, {stream: true}))});
    $('status').textContent = 'Kernel started — run LmP boot checks to verify readiness.';
  } catch (error) { $('status').textContent = 'Boot failed: ' + error.message; }
  finally { busy(false); }
}
async function command(script, proof = false) {
  if (!vm) return;
  busy(true);
  $('status').textContent = proof ? 'Checking LmP boot, services and sandbox enforcement…' : 'Running guest command…';
  try {
    const result = await vm.exec('/bin/sh', ['-s'], {user: proof ? 'root' : $('user').value,
      input: script, timeout: 180000, maxBuffer: 65536});
    show('\n' + result.stdout + result.stderr + '\nExit status: ' + result.exitCode + '\n');
    if (proof && result.exitCode === 0 && result.stdout.includes('LMP_SYSTEMD_PROOF_PASS'))
      await runProfileProof(vm, manifest.profileBinding, async (name, check) => {
        show(`\n${name}\n${check.stdout}${check.stderr}\nExit status: ${check.exitCode}\n`);
        if (check.exitCode !== 0) throw new Error('Profile guest check failed: ' + name);
      });
    $('status').textContent = proof ? (result.exitCode === 0 && result.stdout.includes('LMP_SYSTEMD_PROOF_PASS') ?
      'LMP BOOT CHECKS PASSED' : 'LMP BOOT CHECKS FAILED — inspect output.') : 'Guest command finished: ' + result.exitCode;
  } catch (error) {
    show('\n' + error.message + '\n');
    $('status').textContent = 'Guest command failed: ' + error.message;
  } finally { busy(false); }
}
$('boot').onclick = boot;
$('run').onclick = () => command($('command').value);
$('proof').onclick = async () => {
  busy(true);
  try {
    const response = await fetch('./guest-proof.sh', {cache: 'no-store'});
    if (!response.ok) throw new Error('Cannot load boot checks');
    await command(await response.text(), true);
  } catch (error) { $('status').textContent = error.message; }
  finally { busy(false); }
};
$('reset').onclick = async () => {
  busy(true);
  try {
    await vm?.stop();
    await vm?.exited;
    vm = undefined;
    output = '';
    decoder.decode();
    $('output').textContent = '';
    await boot();
  } catch (error) { $('status').textContent = 'Reset failed: ' + error.message; }
  finally { busy(false); }
};
