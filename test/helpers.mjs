export function png(width = 800, height = 600) { const b = new Uint8Array(24); b.set([137,80,78,71,13,10,26,10]); const v = new DataView(b.buffer); v.setUint32(16,width);v.setUint32(20,height);return b; }
export const photo = () => new File([png()], 'demo.png', { type: 'image/png' });
