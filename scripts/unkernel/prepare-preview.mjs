// SPDX-License-Identifier: MIT
// Static staging only; never imports or executes SDK code. Assisted-by: Briar.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {execFile} from 'node:child_process';
import {promisify, isDeepStrictEqual} from 'node:util';
import {createHash} from 'node:crypto';
import {imageSha256} from './hash.mjs';
import {SDK, sdkSourceFile, verifySdkPackage} from './sdk.mjs';
import {bindBuild} from './accept-userspace.mjs';
export {SDK};

// Test fixtures inject their own hash map; production CLI always uses SDK above.
export async function preparePreview({sdkPackage, image, expectedHash, buildReceipt, destination,
  sourceCheckout = fileURLToPath(new URL('../../', import.meta.url)), sdk = SDK,
  receiptFile, expectedCommit}) {
  const sourceCommit = buildReceipt?.sourceCommit;
  if (buildReceipt?.schema !== 1 || buildReceipt.clean !== true ||
      buildReceipt.imageSha256 !== expectedHash || !/^[a-f0-9]{40}$/.test(buildReceipt.sourceTree || '') ||
      /^0{40}$/.test(buildReceipt.sourceTree))
    throw new Error('A clean source-bound build receipt matching the image is required');
  if (!/^[a-f0-9]{64}$/.test(expectedHash || '') || !/^[a-f0-9]{40}$/.test(sourceCommit || '') || /^0{40}$/.test(sourceCommit))
    throw new Error('Expected image SHA256 and full source commit are required');
  const isProfile = Object.hasOwn(buildReceipt, 'profile') || expectedCommit !== undefined;
  if (isProfile && (!receiptFile || !expectedCommit || expectedCommit !== sourceCommit))
    throw new Error('Profile staging requires the original build receipt and independent expected commit');
  const bindingInput = {sourceCheckout, receiptFile, expectedCommit, image, expectedHash};
  const profileBinding = isProfile ? await bindBuild(bindingInput) : null;
  if (isProfile && !isDeepStrictEqual(JSON.parse(await fs.readFile(receiptFile, 'utf8')), buildReceipt))
    throw new Error('Profile staging receipt differs from bound receipt bytes');
  const {stdout} = await promisify(execFile)('python3', [
    fileURLToPath(new URL('./source_identity.py', import.meta.url)), sourceCheckout,
    '--expected', sourceCommit], {timeout: 60000, maxBuffer: 16384});
  const source = JSON.parse(stdout);
  if (source.sourceTree !== buildReceipt.sourceTree)
    throw new Error('Build receipt source tree does not match the clean checkout');
  const buildReceiptSha256 = profileBinding?.buildReceiptSha256 ||
    createHash('sha256').update(JSON.stringify(buildReceipt)).digest('hex');
  const packageRoot = path.resolve(sdkPackage);
  await verifySdkPackage(packageRoot, sdk);
  if (await imageSha256(image) !== expectedHash) throw new Error('Image SHA256 mismatch');
  // mkdir without recursive mode refuses existing evidence and incomplete stages.
  await fs.mkdir(destination, {mode: 0o700});
  const artifacts = {};
  async function copy(source, relative, expected) {
    const target = path.join(destination, relative);
    await fs.mkdir(path.dirname(target), {recursive: true, mode: 0o700});
    await fs.copyFile(source, target, fs.constants.COPYFILE_EXCL);
    await fs.chmod(target, 0o600);
    const hash = await imageSha256(target);
    if (expected && hash !== expected) throw new Error(`Staged asset hash mismatch: ${relative}`);
    artifacts[relative] = hash;
  }
  for (const [relative, hash] of Object.entries(sdk.files)) {
    const output = 'sdk/' + (relative.startsWith('dist/') ? relative.slice(5) : relative);
    await copy(await sdkSourceFile(packageRoot, relative), output, hash);
  }
  await copy(image, 'dd-unkernel-lmp-image.ext4', expectedHash);
  for (const file of ['index.html', 'app.mjs'])
    await copy(fileURLToPath(new URL(`./preview/${file}`, import.meta.url)), file);
  await copy(fileURLToPath(new URL('./guest-proof.sh', import.meta.url)), 'guest-proof.sh');
  await copy(fileURLToPath(new URL('./profile-proof.mjs', import.meta.url)), 'profile-proof.mjs');
  const manifest = {schema: 1, sourceCommit, sourceTree: source.sourceTree, buildReceiptSha256, imageSha256: expectedHash,
    buildReceiptHashMode: profileBinding ? 'raw-file-bytes' : 'json-stringify',
    imageBytes: (await fs.stat(path.join(destination, 'dd-unkernel-lmp-image.ext4'))).size,
    sdkVersion: sdk.version, sdkArchiveSha256: sdk.archiveSha256, profileBinding, artifacts};
  if (isProfile && !isDeepStrictEqual(await bindBuild(bindingInput), profileBinding))
    throw new Error('Profile build binding changed during preview staging');
  // Written last; incomplete staging never produces a ready artifact manifest.
  await fs.writeFile(path.join(destination, 'artifact.json'), JSON.stringify(manifest, null, 2) + '\n', {flag: 'wx', mode: 0o600});
  return manifest;
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const [sdkPackage, image, expectedHash, receiptFile, destination, ...extra] = process.argv.slice(2);
  if (!destination || (extra.length && (extra.length !== 3 || extra[0] !== '--profile-source')))
    throw new Error('Usage: node prepare-preview.mjs SDK_PACKAGE IMAGE EXPECTED_SHA256 BUILD_RECEIPT_JSON NEW_WEBROOT [--profile-source SOURCE_CHECKOUT EXPECTED_COMMIT]');
  try {
    const buildReceipt = JSON.parse(await fs.readFile(receiptFile, 'utf8'));
    const receipt = await preparePreview({sdkPackage, image, expectedHash, buildReceipt, destination,
      receiptFile, ...(extra.length ? {sourceCheckout: extra[1], expectedCommit: extra[2]} : {})});
    console.log(JSON.stringify({result: 'staged', sourceCommit: receipt.sourceCommit, imageSha256: receipt.imageSha256}));
  } catch (error) { console.error(error.message); process.exitCode = 1; }
}
