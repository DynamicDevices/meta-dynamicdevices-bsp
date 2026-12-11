// SPDX-License-Identifier: MIT
// Shared native/browser guest checks, not hardware acceptance. Assisted-by: Briar.
export function checkProfileBinding(binding, expectedHash) {
  if (!binding || !['imx8mm-jaguar-dt510', 'imx93-jaguar-eink'].includes(binding.machine) ||
      !/^[a-f0-9]{64}$/.test(expectedHash || '') || binding.imageSha256 !== expectedHash ||
      !Array.isArray(binding.additionalPackages) || binding.additionalPackages.some(p => typeof p !== 'string'))
    throw new Error('Profile binding does not match the selected image/MACHINE');
}

export async function runProfileProof(vm, binding, record, prefix = '') {
  if (!binding) return;
  checkProfileBinding(binding, binding.imageSha256);
  const result = await vm.exec('/bin/cat', ['/usr/lib/dd-unkernel-test.json'], {
    user: 'root', timeout: 10000, maxBuffer: 8192,
  });
  await record(prefix + 'profile-identity.txt', result);
  const identity = JSON.parse(result.stdout);
  if (identity.schema !== 1 || identity.mode !== 'userspace-test-only' ||
      identity.machine !== binding.machine || identity.targetArch !== 'aarch64' ||
      identity.distro !== 'lmp-base' || identity.hardwareAcceptance !== false ||
      identity.factoryOtaAcceptance !== false ||
      JSON.stringify(identity.additionalPackages) !== JSON.stringify(binding.additionalPackages))
    throw new Error('Guest profile identity differs from bound build receipt');
  if (binding.machine === 'imx8mm-jaguar-dt510') {
    await record(prefix + 'cpu-gstreamer.txt', await vm.exec('/bin/sh', ['-ec',
      'gst-launch-1.0 -q videotestsrc num-buffers=3 ! videoconvert ! fakesink'], {
      user: 'fio', timeout: 30000, maxBuffer: 8192,
    }));
  }
}
