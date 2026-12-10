import { readFile, readdir } from 'node:fs/promises';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
export const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv);
const dir = new URL('../contracts/schemas/', import.meta.url);
for (const name of await readdir(dir)) if (name.endsWith('.json')) ajv.addSchema(JSON.parse(await readFile(new URL(name, dir), 'utf8')));
export class InputError extends Error { constructor(message, code = 'invalid_request', status = 400) { super(message); this.code = code; this.status = status; } }
export function validate(name, value) {
  const check = ajv.getSchema(`https://ai-pet.local/contracts/${name}.schema.json`);
  if (!check(value)) throw new InputError(`資料格式不符：${check.errors.map(e => `${e.instancePath || '/'} ${e.message}`).slice(0, 3).join('；')}`);
  return value;
}
export function assert(condition, message, code, status) { if (!condition) throw new InputError(message, code, status); }
