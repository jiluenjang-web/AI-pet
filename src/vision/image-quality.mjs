/**
 * 不靠外部套件，從檔頭判斷實際格式與尺寸。
 * 用來擋掉副檔名或 MIME 造假的檔案，以及解析度太低的照片。
 */
export const MIN_SHORT_SIDE = 200;

export function readImageInfo(buffer) {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

  if (bytes.length >= 24 && bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) {
    return { type: "image/png", width: view.getUint32(16), height: view.getUint32(20) };
  }

  if (bytes.length >= 4 && bytes[0] === 0xff && bytes[1] === 0xd8) {
    let offset = 2;
    while (offset + 9 < bytes.length) {
      if (bytes[offset] !== 0xff) { offset += 1; continue; }
      const marker = bytes[offset + 1];
      if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7) || marker === 0xff) {
        offset += marker === 0xff ? 1 : 2;
        continue;
      }
      const length = view.getUint16(offset + 2);
      // SOF0-SOF15，排除 DHT(C4)、JPG(C8)、DAC(CC)
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        return { type: "image/jpeg", width: view.getUint16(offset + 7), height: view.getUint16(offset + 5) };
      }
      offset += 2 + length;
    }
    return { type: "image/jpeg", width: null, height: null };
  }

  const ascii = (start, end) => String.fromCharCode(...bytes.subarray(start, end));
  if (bytes.length >= 30 && ascii(0, 4) === "RIFF" && ascii(8, 12) === "WEBP") {
    const chunk = ascii(12, 16);
    if (chunk === "VP8X") {
      const width = 1 + (bytes[24] | (bytes[25] << 8) | (bytes[26] << 16));
      const height = 1 + (bytes[27] | (bytes[28] << 8) | (bytes[29] << 16));
      return { type: "image/webp", width, height };
    }
    if (chunk === "VP8 ") {
      return { type: "image/webp", width: view.getUint16(26, true) & 0x3fff, height: view.getUint16(28, true) & 0x3fff };
    }
    if (chunk === "VP8L") {
      const bits = view.getUint32(21, true);
      return { type: "image/webp", width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 };
    }
    return { type: "image/webp", width: null, height: null };
  }

  return null;
}

export const issues = ['blur', 'too_dark', 'overexposed', 'glare', 'occluded', 'not_pet', 'low_resolution'];
export const tips = { blur: '請對焦目標部位後重拍。', too_dark: '請移到均勻明亮的光線下重拍。', overexposed: '請避開強光，保留組織細節。', glare: '請調整角度減少反光。', occluded: '請調整角度，讓目標部位入鏡。', not_pet: '請選取狗或貓的照片。', low_resolution: '請選取原始照片，短邊至少 200 像素。', no_eye_visible: '請讓該側眼睛清楚入鏡。', no_tongue_visible: '請讓舌部自然清楚入鏡。' };
