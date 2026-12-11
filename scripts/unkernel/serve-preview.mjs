// SPDX-License-Identifier: MIT
// Private static artifacts only: no shell/upload/proxy/control API.
// Derived from the accepted infra Range server. Assisted-by: Briar.
import {createServer} from 'node:http';
import {createReadStream} from 'node:fs';
import {readFile, realpath, stat, lstat} from 'node:fs/promises';
import {resolve, extname, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {timingSafeEqual} from 'node:crypto';
import {SDK} from './sdk.mjs';
import {imageSha256} from './hash.mjs';
import {checkProfileBinding} from './profile-proof.mjs';

const mime = {'.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript',
  '.wasm': 'application/wasm', '.json': 'application/json', '.sh': 'text/plain; charset=utf-8'};

export async function createPreviewServer(directory, {sdk = SDK, token} = {}) {
  const root = await realpath(directory);
  const manifest = JSON.parse(await readFile(resolve(root, 'artifact.json'), 'utf8'));
  if (manifest.schema !== 1 || manifest.sdkVersion !== sdk.version ||
      manifest.sdkArchiveSha256 !== sdk.archiveSha256 ||
      !/^[a-f0-9]{40}$/.test(manifest.sourceTree || '') || /^0{40}$/.test(manifest.sourceTree) ||
      !/^[a-f0-9]{64}$/.test(manifest.imageSha256 || '') ||
      !/^[a-f0-9]{40}$/.test(manifest.sourceCommit || '') || /^0{40}$/.test(manifest.sourceCommit))
    throw new Error('Unsupported or invalid artifact manifest');
  if (manifest.profileBinding) {
    checkProfileBinding(manifest.profileBinding, manifest.imageSha256);
    if (manifest.profileBinding.sourceCommit !== manifest.sourceCommit ||
        manifest.profileBinding.sourceTree !== manifest.sourceTree ||
        manifest.profileBinding.hardwareAcceptance !== false ||
        manifest.profileBinding.factoryOtaAcceptance !== false ||
        manifest.profileBinding.testSigningInputs?.deploymentTrust !== false)
      throw new Error('Unsupported or invalid userspace profile manifest');
  }
  const allowed = new Set(['index.html', 'app.mjs', 'guest-proof.sh', 'profile-proof.mjs', 'dd-unkernel-lmp-image.ext4']);
  const sdkHashes = {};
  for (const [file, hash] of Object.entries(sdk.files)) {
    const name = 'sdk/' + (file.startsWith('dist/') ? file.slice(5) : file);
    allowed.add(name);
    sdkHashes[name] = hash;
  }
  if (!manifest.artifacts || Object.keys(manifest.artifacts).length !== allowed.size)
    throw new Error('Artifact allowlist mismatch');
  for (const file of allowed) {
    const target = await realpath(resolve(root, file));
    if (!target.startsWith(root + sep)) throw new Error('Artifact escapes webroot');
    const hash = await imageSha256(target);
    if (hash !== manifest.artifacts[file] || (sdkHashes[file] && hash !== sdkHashes[file]) ||
        (file === 'dd-unkernel-lmp-image.ext4' && hash !== manifest.imageSha256))
      throw new Error(`Artifact hash mismatch: ${file}`);
  }
  allowed.add('artifact.json');
  if (!/^[a-f0-9]{64}$/.test(token || ''))
    throw new Error('A per-launch random 32-byte token is required');
  const authentic = value => typeof value === 'string' &&
    /^[a-f0-9]{64}$/.test(value) && timingSafeEqual(Buffer.from(value), Buffer.from(token));
  return createServer(async (req, res) => {
    try {
      if (!['GET', 'HEAD'].includes(req.method)) { res.writeHead(405, {Allow: 'GET, HEAD'}).end(); return; }
      const host = new URL('http://' + (req.headers.host || '')).hostname;
      if (!['127.0.0.1', 'localhost'].includes(host)) { res.writeHead(403).end(); return; }
      const url = new URL(req.url, 'http://127.0.0.1');
      // Initial browser navigation exchanges the launch secret for a host-only
      // HttpOnly cookie. Never log the URL; redirect strips it before loading assets.
      if (url.pathname === '/' && authentic(url.searchParams.get('token'))) {
        res.writeHead(303, {Location: '/', 'Cache-Control': 'no-store',
          'Referrer-Policy': 'no-referrer',
          'Set-Cookie': `unkernel_preview=${token}; HttpOnly; SameSite=Strict; Path=/`}).end();
        return;
      }
      const cookie = (req.headers.cookie || '').split(';').map(part => part.trim())
        .find(part => part.startsWith('unkernel_preview='))?.slice('unkernel_preview='.length);
      const bearer = req.headers.authorization?.replace(/^Bearer /, '');
      if (!authentic(cookie) && !authentic(bearer)) {
        res.writeHead(401, {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer'}).end();
        return;
      }
      const name = decodeURIComponent(url.pathname);
      const relative = name === '/' ? 'index.html' : name.slice(1);
      if (!allowed.has(relative)) { res.writeHead(404).end(); return; }
      const file = await realpath(resolve(root, relative));
      if (!file.startsWith(root + sep)) { res.writeHead(403).end(); return; }
      const info = await stat(file);
      if (!info.isFile()) throw new Error('Not a file');
      const headers = {'Content-Type': mime[extname(file)] || 'application/octet-stream',
        'Referrer-Policy': 'no-referrer',
        'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
        'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp'};
      let start = 0, end = info.size - 1, code = 200;
      if (req.headers.range) {
        const match = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range);
        const invalid = () => res.writeHead(416, {'Content-Range': `bytes */${info.size}`}).end();
        if (!match || (!match[1] && !match[2])) { invalid(); return; }
        start = match[1] ? Number(match[1]) : Math.max(0, info.size - Number(match[2]));
        if (match[1] && match[2]) end = Math.min(end, Number(match[2]));
        if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start > end || start >= info.size) {
          invalid(); return;
        }
        headers['Content-Range'] = `bytes ${start}-${end}/${info.size}`;
        code = 206;
      }
      headers['Content-Length'] = Math.max(0, end - start + 1);
      res.writeHead(code, headers);
      if (req.method === 'HEAD' || info.size === 0) res.end();
      else {
        const stream = createReadStream(file, {start, end});
        stream.on('error', () => res.destroy());
        res.on('close', () => stream.destroy());
        stream.pipe(res);
      }
    } catch { if (!res.headersSent) res.writeHead(404); res.end(); }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [directory, portText, tokenFile, ...extra] = process.argv.slice(2);
  if (directory === '--check' && portText && !tokenFile && !extra.length) {
    // Validate artifacts without opening a listening socket or a usable session.
    const {randomBytes} = await import('node:crypto');
    const checked = await createPreviewServer(portText, {token: randomBytes(32).toString('hex')});
    checked.close();
    console.log('PREVIEW_ARTIFACTS_VERIFIED');
  } else {
  const port = Number(portText);
  if (!directory || !Number.isInteger(port) || port < 1 || port > 65535 || !tokenFile || extra.length)
    throw new Error('Usage: node serve-preview.mjs WEBROOT LOOPBACK_PORT PRIVATE_TOKEN_FILE');
  const tokenInfo = await lstat(tokenFile);
  if (!tokenInfo.isFile() || (tokenInfo.mode & 0o777) !== 0o600 || tokenInfo.uid !== process.getuid())
    throw new Error('Token file must be owned by this user with mode0600');
  const token = (await readFile(tokenFile, 'utf8')).trim();
  const server = await createPreviewServer(directory, {token});
  server.on('error', error => { console.error(error.message); process.exitCode = 1; });
  server.listen(port, '127.0.0.1', () => console.log(JSON.stringify({url: `http://127.0.0.1:${port}/`} )));
  }
}
