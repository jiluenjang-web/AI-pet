import { eyeFields } from './eye.mjs';
import { tongueFields } from './tongue.mjs';
export { eyeFields, tongueFields };
export const fields = body => body === 'eye' ? eyeFields : tongueFields;
