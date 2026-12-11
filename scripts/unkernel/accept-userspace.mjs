// SPDX-License-Identifier: MIT
// Exact-source native profile acceptance, not hardware acceptance. Assisted-by: Briar.
import fs from 'node:fs/promises';
import path from 'node:path';
import {execFile} from 'node:child_process';
import {promisify, isDeepStrictEqual} from 'node:util';
import {createHash} from 'node:crypto';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {acceptance, imageSha256} from './test-guest.mjs';
import {loadSdkManifest, verifySdkEntry} from './sdk.mjs';
const exec = promisify(execFile);
const scripts = fileURLToPath(new URL('.', import.meta.url));

export async function bindBuild({sourceCheckout, receiptFile, expectedCommit, image, expectedHash}) {
  if (!/^[a-f0-9]{40}$/.test(expectedCommit || '') || /^0+$/.test(expectedCommit))
    throw new Error('An independent exact source commit is required');
  const bytes = await fs.readFile(receiptFile);
  const build = JSON.parse(bytes.toString('utf8'));
  if (build.schema !== 1 || build.clean !== true || build.sourceCommit !== expectedCommit || build.imageSha256 !== expectedHash ||
      !/^[a-f0-9]{40}$/.test(build.sourceTree || '') || /^0+$/.test(build.sourceTree))
    throw new Error('Build receipt does not bind clean expected source/image');
  const machine = build.resolved?.machine;
  if (!['imx8mm-jaguar-dt510', 'imx93-jaguar-eink'].includes(machine) ||
      build.profile !== `kas/unkernel-tests/${machine}.yml`)
    throw new Error('Unknown or mismatched build profile');
  const directory = path.dirname(path.resolve(receiptFile));
  const python = async (name, args) => JSON.parse((await exec('python3', [path.join(scripts, name), ...args],
    {timeout: 60000, maxBuffer: 1048576})).stdout);
  const source = await python('source_identity.py', [sourceCheckout, '--expected', expectedCommit]);
  const harnessSource = await python('source_identity.py', [path.resolve(scripts, '../..')]);
  if (source.sourceTree !== build.sourceTree) throw new Error('Build source tree mismatch');
  if (await imageSha256(image) !== expectedHash ||
      await imageSha256(path.join(sourceCheckout, build.profile)) !== build.profileSha256)
    throw new Error('Image/profile content differs from build receipt');
  const resolved = await python('check-userspace-config.py', [path.join(directory, 'image.env'), machine]);
  if (!isDeepStrictEqual(resolved, build.resolved)) throw new Error('Resolved metadata binding mismatch');
  const kernelToolchain = await python('check-userspace-config.py',
    ['--kernel', path.join(directory, 'kernel.env'), machine]);
  if (!isDeepStrictEqual(kernelToolchain, build.kernelToolchain))
    throw new Error('Kernel toolchain binding missing or mismatched');
  const dependencies = await python('dependency-identity.py', [sourceCheckout]);
  if (!isDeepStrictEqual(dependencies, build.dependencies)) throw new Error('Actual dependency snapshot mismatch');
  const testSigningInputs = await python('signing-inputs.py',
    [path.join(sourceCheckout, 'scripts/unkernel/public-test-inputs.json'),
      '--environment', path.join(directory, 'image.env')]);
  if (!isDeepStrictEqual(testSigningInputs, build.testSigningInputs))
    throw new Error('Public test signing input binding missing or mismatched');
  const manifests = Object.entries(build.packageManifests || {});
  const artifacts = build.imageArtifacts;
  const prefix = `dd-unkernel-userspace-image-${machine}`;
  const imageName = artifacts?.imageName;
  if (typeof imageName !== 'string' || path.basename(imageName) !== imageName ||
      !imageName.endsWith('.ext4') ||
      !(imageName.startsWith(prefix + '-') || imageName === prefix + '.ext4' || imageName === prefix + '.rootfs.ext4') ||
      artifacts.manifestName !== imageName.replace(/(?:\.rootfs)?\.ext4$/, '.manifest') ||
      manifests.length !== 1 || manifests[0][0] !== artifacts.manifestName)
    throw new Error('Current image/package manifest binding missing or mismatched');
  for (const [name, hash] of manifests) {
    if (path.basename(name) !== name || !name.endsWith('.manifest') || !/^[a-f0-9]{64}$/.test(hash) ||
        await imageSha256(path.join(directory, name)) !== hash)
      throw new Error('Package manifest binding mismatch');
  }
  return {machine, imageSha256: expectedHash, additionalPackages: resolved.additionalPackages,
    sourceCommit: source.sourceCommit, sourceTree: source.sourceTree,
    buildReceiptSha256: createHash('sha256').update(bytes).digest('hex'), profileSha256: build.profileSha256,
    buildReceiptHashMode: 'raw-file-bytes',
    harnessSource,
    environmentSha256: resolved.environmentSha256, kernelToolchain, dependencies, testSigningInputs,
    imageArtifacts: artifacts, packageManifests: build.packageManifests,
    hardwareAcceptance: false, factoryOtaAcceptance: false};
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const [entry, image, expectedHash, receiptFile, sourceCheckout, expectedCommit, resultDir, ...extra] = process.argv.slice(2);
  if (!resultDir || (extra.length && (extra.length !== 3 || extra[0] !== '--sdk-manifest')))
    throw new Error('Usage: accept-userspace.mjs SDK_ENTRY IMAGE SHA256 BUILD_JSON SOURCE_CHECKOUT COMMIT NEW_RESULTS [--sdk-manifest FILE SHA256]');
  const deadline = setTimeout(() => { console.error('Profile acceptance exceeded 240 seconds'); process.exit(124); }, 240000);
  try {
    const input = {sourceCheckout, receiptFile, expectedCommit, image, expectedHash};
    const profileBinding = await bindBuild(input);
    const defaultManifest = fileURLToPath(new URL('./sdk-files.json', import.meta.url));
    const selected = await loadSdkManifest(extra.length ? extra[1] : defaultManifest,
      extra.length ? extra[2] : await imageSha256(defaultManifest));
    const verified = await verifySdkEntry(entry, selected.sdk);
    const {createKernel} = await import(pathToFileURL(verified.entry));
    await acceptance({createKernel, image, expectedHash, resultDir, profileBinding,
      sdkNodeSha256: await imageSha256(entry), sdkAssetCount: verified.sdkAssetCount,
      sdkVersion: selected.sdk.version, sdkArchiveSha256: selected.sdk.archiveSha256,
      sdkManifestSha256: selected.manifestSha256,
      finalValidation: async () => {
        if (!isDeepStrictEqual(await bindBuild(input), profileBinding))
          throw new Error('Build binding changed during native acceptance');
      }});
    console.log('UNKERNEL_USERSPACE_NATIVE_ACCEPTANCE_PASS');
  } catch (error) { console.error(error.message); process.exitCode = 1; }
  finally { clearTimeout(deadline); }
}
