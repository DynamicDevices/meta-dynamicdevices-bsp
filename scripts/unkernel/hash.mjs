// SPDX-License-Identifier: MIT
// Stream large image/SDK assets without loading them into JS memory.
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
export async function imageSha256(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}
