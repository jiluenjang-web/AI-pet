import { deflateSync } from 'node:zlib';
function crc32(bytes) { let crc = 0xffffffff; for (const byte of bytes) { crc ^= byte; for (let i=0;i<8;i++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0); } return (crc ^ 0xffffffff) >>> 0; }
function chunk(type, data) { const name=Buffer.from(type);const output=Buffer.alloc(12+data.length);output.writeUInt32BE(data.length);name.copy(output,4);data.copy(output,8);output.writeUInt32BE(crc32(Buffer.concat([name,data])),8+data.length);return output; }
export function png(width = 800, height = 600) { const header=Buffer.alloc(13);header.writeUInt32BE(width);header.writeUInt32BE(height,4);header[8]=8;header[9]=2;return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',header),chunk('IDAT',deflateSync(Buffer.alloc((width*3+1)*height))),chunk('IEND',Buffer.alloc(0))]); }
export const photo = () => new File([png()], 'demo.png', { type: 'image/png' });
